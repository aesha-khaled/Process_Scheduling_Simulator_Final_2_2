
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Iterable, Optional, Sequence


@dataclass(frozen=True, slots=True)
class Process:
    """A CPU-bound process with integer arrival and burst times."""

    pid: str
    arrival_time: int
    burst_time: int

    def __post_init__(self) -> None:
        cleaned_pid = self.pid.strip() if isinstance(self.pid, str) else ""
        if not cleaned_pid:
            raise ValueError("Process ID cannot be empty.")
        if type(self.arrival_time) is not int or self.arrival_time < 0:
            raise ValueError("Arrival Time must be a non-negative integer.")
        if type(self.burst_time) is not int or self.burst_time <= 0:
            raise ValueError("Burst Time must be a positive integer.")
        object.__setattr__(self, "pid", cleaned_pid)


@dataclass(frozen=True, slots=True)
class Segment:
    """One uninterrupted CPU interval. pid=None represents an idle CPU."""

    pid: Optional[str]
    start: int
    end: int

    @property
    def duration(self) -> int:
        return self.end - self.start


@dataclass(frozen=True, slots=True)
class ProcessMetrics:
    pid: str
    arrival_time: int
    burst_time: int
    completion_time: int
    turnaround_time: int
    waiting_time: int


@dataclass(frozen=True, slots=True)
class ScheduleResult:
    algorithm: str
    timeline: tuple[Segment, ...]
    metrics: tuple[ProcessMetrics, ...]
    quantum: Optional[int] = None

    @property
    def average_waiting_time(self) -> float:
        return sum(item.waiting_time for item in self.metrics) / len(self.metrics)

    @property
    def average_turnaround_time(self) -> float:
        return sum(item.turnaround_time for item in self.metrics) / len(self.metrics)

    @property
    def total_time(self) -> int:
        return self.timeline[-1].end if self.timeline else 0


def validate_processes(processes: Iterable[Process]) -> list[Process]:
    """Return a validated copy of processes, rejecting empty/duplicate input."""

    process_list = list(processes)
    if not process_list:
        raise ValueError("Add at least one process before running a scheduler.")

    seen: set[str] = set()
    for process in process_list:
        if not isinstance(process, Process):
            raise TypeError("Every item must be a Process instance.")
        if process.pid in seen:
            raise ValueError(f"Duplicate Process ID: {process.pid}")
        seen.add(process.pid)
    return process_list


def build_schedule_result(
    algorithm: str,
    processes: Sequence[Process],
    timeline: Sequence[Segment],
    quantum: Optional[int] = None,
) -> ScheduleResult:
    """Validate a CPU timeline and calculate all process metrics."""

    process_list = validate_processes(processes)
    if not timeline:
        raise ValueError("The schedule timeline cannot be empty.")

    known_pids = {process.pid for process in process_list}
    completion: dict[str, int] = {}
    expected_start = 0

    for segment in timeline:
        if segment.start != expected_start:
            raise ValueError("Timeline intervals must be continuous and ordered.")
        if segment.end <= segment.start:
            raise ValueError("Timeline intervals must have a positive duration.")
        if segment.pid is not None:
            if segment.pid not in known_pids:
                raise ValueError(f"Unknown process in timeline: {segment.pid}")
            completion[segment.pid] = segment.end
        expected_start = segment.end

    missing = known_pids - completion.keys()
    if missing:
        raise ValueError(f"Processes were not completed: {', '.join(sorted(missing))}")

    metrics: list[ProcessMetrics] = []
    for process in process_list:
        completion_time = completion[process.pid]
        turnaround_time = completion_time - process.arrival_time
        waiting_time = turnaround_time - process.burst_time
        if waiting_time < 0:
            raise ValueError(f"Invalid schedule: negative waiting time for {process.pid}.")
        metrics.append(
            ProcessMetrics(
                pid=process.pid,
                arrival_time=process.arrival_time,
                burst_time=process.burst_time,
                completion_time=completion_time,
                turnaround_time=turnaround_time,
                waiting_time=waiting_time,
            )
        )

    return ScheduleResult(algorithm, tuple(timeline), tuple(metrics), quantum)


def schedule_fcfs(processes: list[Process]) -> ScheduleResult:
    """First Come First Served. Ties keep the user's original input order."""

    process_list = validate_processes(processes)
    ordered = sorted(enumerate(process_list), key=lambda item: (item[1].arrival_time, item[0]))

    timeline: list[Segment] = []
    current_time = 0
    for _, process in ordered:
        if current_time < process.arrival_time:
            timeline.append(Segment(None, current_time, process.arrival_time))
            current_time = process.arrival_time
        start = current_time
        current_time += process.burst_time
        timeline.append(Segment(process.pid, start, current_time))

    return build_schedule_result("FCFS", process_list, timeline)


def schedule_sjn(processes: list[Process]) -> ScheduleResult:
    """Shortest Job Next (non-preemptive SJF).

    At each dispatch the shortest job among arrived processes is chosen. Ties are
    broken by earlier arrival time and then original input order. A running
    process is never interrupted.
    """

    process_list = validate_processes(processes)
    remaining = set(range(len(process_list)))
    timeline: list[Segment] = []
    current_time = 0

    while remaining:
        available = [i for i in remaining if process_list[i].arrival_time <= current_time]

        if not available:
            next_arrival = min(process_list[i].arrival_time for i in remaining)
            timeline.append(Segment(None, current_time, next_arrival))
            current_time = next_arrival
            continue

        selected = min(
            available,
            key=lambda i: (process_list[i].burst_time, process_list[i].arrival_time, i),
        )
        process = process_list[selected]
        start = current_time
        current_time += process.burst_time
        timeline.append(Segment(process.pid, start, current_time))
        remaining.remove(selected)

    return build_schedule_result("SJN (Non-Preemptive)", process_list, timeline)


def schedule_round_robin(processes: list[Process], quantum: int) -> ScheduleResult:
    """Run each ready process for at most ``quantum`` time units (FIFO queue).

    When a time slice ends, processes that arrived at or before that boundary
    enter the ready queue before the unfinished process is re-queued.
    """

    process_list = validate_processes(processes)
    if type(quantum) is not int or quantum <= 0:
        raise ValueError("Time Quantum must be a positive integer.")

    arrivals = sorted(enumerate(process_list), key=lambda item: (item[1].arrival_time, item[0]))
    remaining = [process.burst_time for process in process_list]
    ready: deque[int] = deque()
    timeline: list[Segment] = []
    next_arrival = 0
    completed = 0
    current_time = 0

    def enqueue_arrivals() -> None:
        nonlocal next_arrival
        while next_arrival < len(arrivals) and arrivals[next_arrival][1].arrival_time <= current_time:
            ready.append(arrivals[next_arrival][0])
            next_arrival += 1

    while completed < len(process_list):
        if not ready and next_arrival < len(arrivals):
            upcoming = arrivals[next_arrival][1].arrival_time
            if current_time < upcoming:
                timeline.append(Segment(None, current_time, upcoming))
                current_time = upcoming
        enqueue_arrivals()
        if not ready:
            raise RuntimeError("Ready queue is empty while unfinished processes remain.")

        index = ready.popleft()
        run_time = min(quantum, remaining[index])
        start = current_time
        current_time += run_time
        remaining[index] -= run_time
        timeline.append(Segment(process_list[index].pid, start, current_time))

        enqueue_arrivals()
        if remaining[index] > 0:
            ready.append(index)
        else:
            completed += 1

    return build_schedule_result("Round Robin", process_list, timeline, quantum)


def run_algorithm(
    algorithm: str, processes: list[Process], quantum: int | None = None
) -> ScheduleResult:
    normalized = algorithm.strip().upper()
    if normalized == "FCFS":
        return schedule_fcfs(processes)
    if normalized in {"SJN", "SJF", "SJN (NON-PREEMPTIVE)"}:
        return schedule_sjn(processes)
    if normalized in {"RR", "ROUND ROBIN"}:
        if quantum is None:
            raise ValueError("Enter a Time Quantum to run Round Robin.")
        return schedule_round_robin(processes, quantum)
    raise ValueError(f"Unknown scheduling algorithm: {algorithm}")


def compare_algorithms(processes: list[Process], quantum: int) -> dict[str, ScheduleResult]:
    process_list = validate_processes(processes)
    return {
        "FCFS": schedule_fcfs(process_list),
        "SJN": schedule_sjn(process_list),
        "Round Robin": schedule_round_robin(process_list, quantum),
    }
