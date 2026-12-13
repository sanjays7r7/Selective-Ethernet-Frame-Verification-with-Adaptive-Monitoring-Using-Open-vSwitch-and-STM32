# Experiment evidence

These terminal views were captured from the project’s shared development screenshots. Each illustrates a separate check. The full [five-row CSV](../../results/phase9.csv) was transcribed from the supplied terminal output.

## End-to-end verification

The selected flow counter rises by ten. The receiver reports no missing or duplicate sequences. The older port mirror also counts other frames, so its aggregate counter is separate from the UDP result.

![Baseline verification and mirror counters](baseline.jpg)

## Automatic expiration

The monitor reaches its ten-packet capture limit while the temporary rule is active. After expiration the monitor records zero matching packets.

![Temporary OpenFlow rule verification](openflow.jpg)

## Explicit removal

The flow manager checks the same sequence of states using an explicit removal command.

![Flow manager test result](manager.jpg)

## Loss sweep

The terminal shows the final two loss settings and the five-cycle summary. A short transmission window appears above the results. Such windows are excluded from detection decisions.

![Reliability sweep completion](cycles.jpg)

[Back to the project](../../README.md)
