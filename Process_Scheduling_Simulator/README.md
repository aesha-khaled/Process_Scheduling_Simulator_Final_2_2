# CPU Process Scheduling Simulator

A desktop app (Python + Tkinter + Matplotlib) that simulates three CPU scheduling algorithms:

- **FCFS** (First Come First Served)
- **SJN** (Shortest Job Next, non-preemptive)
- **Round Robin**

It draws a Gantt chart, calculates the waiting and turnaround times for every process, and compares the algorithms.

## Requirements

- Python 3.10 or newer
- Tkinter (the GUI library)
- Matplotlib 3.7 or newer

## Installation and running

### Linux (Ubuntu / Debian)

```bash
# 1. Unzip and enter the project folder
unzip Process_Scheduling_Simulator_Final_2_2.zip
cd Process_Scheduling_Simulator

# 2. Install the dependencies
sudo apt update
sudo apt install python3 python3-tk python3-matplotlib

# 3. Run the app
python3 main.py
```

If you prefer pip, use `pip3 install matplotlib --break-system-packages` instead of `python3-matplotlib`.

### Windows

1. Install Python 3.10+ from python.org and tick **"Add Python to PATH"**.
2. Double-click `run.bat`. It installs Matplotlib on the first run, then starts the app.

Or from a terminal in the project folder:

```powershell
py -m pip install -r requirements.txt
py main.py
```

### macOS

```bash
brew install python-tk
pip3 install -r requirements.txt
python3 main.py
```

## How to use the app

1. **Add a process.** Enter a unique Process ID, an Arrival Time (0 or more) and a Burst Time (greater than 0), then press **Add Process** or Enter.
2. **Manage the list.** The *Current Processes* table shows everything you added.
   - Click ✎ to edit a row (Enter saves, Esc cancels).
   - Click ✕ to delete a row.
   - **Load sample** inserts P1(0,5), P2(1,3), P3(2,1), P4(3,2).
   - **Clear all** empties the list.
3. **Choose an algorithm.** The **Time Quantum** field appears only for Round Robin.
   - **Run selected** runs the chosen algorithm.
   - **Run all** runs FCFS, SJN and Round Robin together. Round Robin uses the last Time Quantum entered (2 by default).
4. **Read the results.** They update automatically when you change a process, the algorithm or the quantum.
   - **Gantt chart:** a timeline of which process uses the CPU and when. The start and end times appear under each block, and you can hover over a block for details. *Run all* shows three charts stacked.
   - **Process metrics:** Completion, Turnaround and Waiting time for each process, plus the averages and a summary table.
   - **Comparison:** charts of waiting and turnaround time, and the algorithm with the lowest averages.
5. **Resize the panels.** Drag the divider between the two panels. The layout adjusts when the window gets narrow.

## Definitions

| Term | Meaning |
|---|---|
| Arrival Time | The time the process enters the ready queue |
| Burst Time | The CPU time the process needs |
| Completion Time | The time the process finishes |
| Turnaround Time | Completion Time − Arrival Time |
| Waiting Time | Turnaround Time − Burst Time |

Averages are arithmetic means.

### The algorithms

- **FCFS:** processes run in order of arrival. Ties keep the input order.
- **SJN:** among the processes that have arrived, the one with the shortest burst runs next. Ties are broken by arrival time, then input order. A running process is never interrupted.
- **Round Robin:** processes wait in a FIFO queue and each runs for at most one time quantum per turn. A process that arrives at the end of a slice is queued before the process that was preempted.
- If no process is ready, the timeline shows an **IDLE** block.

## Example

Using **Load sample** (P1(0,5), P2(1,3), P3(2,1), P4(3,2)), click **Run all** and compare the averages in the **Comparison** tab.

## Running the tests

```bash
python3 -m unittest test_scheduler -v
```

## Troubleshooting

| Problem | Fix |
|---|---|
| `No module named tkinter` | Linux: `sudo apt install python3-tk` |
| `No module named matplotlib` | `sudo apt install python3-matplotlib` or `pip3 install matplotlib --break-system-packages` |
| `python3: command not found` | `sudo apt install python3` |
| Python version error | Check with `python3 --version`. You need 3.10 or newer. |
| `py is not recognized` (Windows) | Reinstall Python and tick "Add Python to PATH" |

## Project files

```text
main.py            Entry point
ui.py              Interface: process editor, Gantt chart, charts
scheduler.py       Process model, metrics and the three algorithms (no GUI code)
test_scheduler.py  Unit tests
requirements.txt   Python dependency (matplotlib)
run.bat            Windows launcher
```