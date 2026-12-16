"""Automated unit tests for FCFS, non-preemptive SJN, and Round Robin."""

import unittest

from scheduler import (
    Process,
    compare_algorithms,
    run_algorithm,
    schedule_fcfs,
    schedule_round_robin,
    schedule_sjn,
    validate_processes,
)


class SchedulingAlgorithmTests(unittest.TestCase):
    def setUp(self) -> None:
        self.sample = [
            Process("P1", 0, 5),
            Process("P2", 1, 3),
            Process("P3", 2, 1),
            Process("P4", 3, 2),
        ]

    def test_fcfs_sample_averages_and_metrics(self) -> None:
        result = schedule_fcfs(self.sample)
        self.assertEqual(result.average_waiting_time, 4.0)
        self.assertEqual(result.average_turnaround_time, 6.75)
        self.assertEqual(
            [(m.pid, m.completion_time, m.turnaround_time, m.waiting_time) for m in result.metrics],
            [
                ("P1", 5, 5, 0),
                ("P2", 8, 7, 4),
                ("P3", 9, 7, 6),
                ("P4", 11, 8, 6),
            ],
        )

    def test_sjn_is_non_preemptive_and_chooses_only_arrived_processes(self) -> None:
        result = schedule_sjn(self.sample)
        self.assertEqual(result.average_waiting_time, 3.25)
        self.assertEqual(result.average_turnaround_time, 6.0)
        self.assertEqual(
            [(segment.pid, segment.start, segment.end) for segment in result.timeline],
            [("P1", 0, 5), ("P3", 5, 6), ("P4", 6, 8), ("P2", 8, 11)],
        )

        late_arrivals = [Process("A", 0, 7), Process("B", 2, 2), Process("C", 3, 1)]
        late_result = schedule_sjn(late_arrivals)
        self.assertEqual(
            [(segment.pid, segment.start, segment.end) for segment in late_result.timeline],
            [("A", 0, 7), ("C", 7, 8), ("B", 8, 10)],
        )

    def test_round_robin_sample_and_quantum_boundary_rule(self) -> None:
        result = schedule_round_robin(self.sample, 2)
        self.assertEqual(result.average_waiting_time, 4.5)
        self.assertEqual(result.average_turnaround_time, 7.25)
        self.assertEqual(
            [(segment.pid, segment.start, segment.end) for segment in result.timeline],
            [
                ("P1", 0, 2),
                ("P2", 2, 4),
                ("P3", 4, 5),
                ("P1", 5, 7),
                ("P4", 7, 9),
                ("P2", 9, 10),
                ("P1", 10, 11),
            ],
        )

    def test_cpu_idle_periods_are_recorded(self) -> None:
        processes = [Process("P1", 2, 3), Process("P2", 7, 1)]
        for scheduler in (schedule_fcfs, schedule_sjn):
            result = scheduler(processes)
            self.assertEqual(
                [(item.pid, item.start, item.end) for item in result.timeline],
                [(None, 0, 2), ("P1", 2, 5), (None, 5, 7), ("P2", 7, 8)],
            )
        rr_result = schedule_round_robin(processes, 2)
        self.assertEqual(
            [(item.pid, item.start, item.end) for item in rr_result.timeline],
            [(None, 0, 2), ("P1", 2, 4), ("P1", 4, 5), (None, 5, 7), ("P2", 7, 8)],
        )

    def test_round_robin_single_process_can_use_multiple_slices(self) -> None:
        result = schedule_round_robin([Process("Solo", 0, 5)], 2)
        self.assertEqual(
            [(item.start, item.end) for item in result.timeline],
            [(0, 2), (2, 4), (4, 5)],
        )
        self.assertEqual(result.average_waiting_time, 0.0)
        self.assertEqual(result.average_turnaround_time, 5.0)

    def test_arrival_tie_order_is_stable(self) -> None:
        processes = [Process("P2", 0, 2), Process("P1", 0, 2)]
        result = schedule_fcfs(processes)
        self.assertEqual([item.pid for item in result.timeline], ["P2", "P1"])

    def test_comparison_and_dispatcher_return_all_algorithms(self) -> None:
        results = compare_algorithms(self.sample, 2)
        self.assertEqual(set(results), {"FCFS", "SJN", "Round Robin"})
        self.assertEqual(run_algorithm("FCFS", self.sample).algorithm, "FCFS")
        self.assertEqual(run_algorithm("SJN (Non-Preemptive)", self.sample).algorithm, "SJN (Non-Preemptive)")
        self.assertEqual(run_algorithm("Round Robin", self.sample, 2).quantum, 2)

    def test_invalid_process_sets_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            validate_processes([])
        with self.assertRaises(ValueError):
            validate_processes([Process("P1", 0, 1), Process("P1", 2, 3)])
        with self.assertRaises(ValueError):
            Process("P1", -1, 2)
        with self.assertRaises(ValueError):
            Process("P1", 0, 0)
        with self.assertRaises(ValueError):
            Process("   ", 0, 1)
        with self.assertRaises(ValueError):
            Process("P1", True, 1)

    def test_invalid_quantum_and_unknown_algorithm_are_rejected(self) -> None:
        for quantum in (0, -1, 1.5, True):
            with self.subTest(quantum=quantum):
                with self.assertRaises(ValueError):
                    schedule_round_robin(self.sample, quantum)
        with self.assertRaises(ValueError):
            run_algorithm("Priority", self.sample)
        with self.assertRaises(ValueError):
            run_algorithm("Round Robin", self.sample)

    def test_all_processes_receive_exactly_their_burst_time(self) -> None:
        for result in (
            schedule_fcfs(self.sample),
            schedule_sjn(self.sample),
            schedule_round_robin(self.sample, 2),
        ):
            total_by_pid = {process.pid: 0 for process in self.sample}
            for segment in result.timeline:
                if segment.pid is not None:
                    total_by_pid[segment.pid] += segment.duration
            self.assertEqual(
                total_by_pid,
                {process.pid: process.burst_time for process in self.sample},
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
