import time
import select
from types import SimpleNamespace
import adaptive_controller as controller

original_experiment = controller.experiment
original_select = select.select

longest_wait = 0
longest_gap = 0
last_return = 0

def measured_select(r, w, x, timeout):
    global longest_wait, longest_gap, last_return

    start = time.monotonic()

    if last_return:
        longest_gap = max(longest_gap, start - last_return)

    result = original_select(r, w, x, timeout)

    last_return = time.monotonic()
    extra = last_return - start - timeout
    longest_wait = max(longest_wait, extra)

    return result


def measured_experiment(sender, receiver, window):
    global longest_wait, longest_gap, last_return

    longest_wait = 0
    longest_gap = 0
    last_return = 0

    start = time.monotonic()
    cpu_start = time.process_time()

    result = original_experiment(sender, receiver, window)

    elapsed = time.monotonic() - start
    cpu = time.process_time() - cpu_start

    if result[0] != controller.COUNT or longest_wait > 0.1 or longest_gap > 0.1:
        print("----- TIMING DIAGNOSTICS -----")
        print("Window:", window)
        print("Elapsed seconds:", round(elapsed, 3))
        print("CPU seconds:", round(cpu, 3))
        print("Extra wait ms:", round(longest_wait * 1000, 2))
        print("Loop gap ms:", round(longest_gap * 1000, 2))
        print("------------------------------")

    return result


controller.select = SimpleNamespace(select=measured_select)
controller.experiment = measured_experiment

controller.main()
