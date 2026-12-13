class AnomalyDetector:

    def __init__(self):
        self.threshold = 1.0
        self.recovery_threshold = 0.2
        self.bad_windows = 0
        self.good_windows = 0
        self.mirroring = False
        self.start_time = None
        self.minimum_duration = 5

    def update(self, loss, now):

        if not 0 <= loss <= 100:
            raise ValueError("Invalid loss percentage")

        if not self.mirroring:

            if loss > self.threshold:
                self.bad_windows += 1
            else:
                self.bad_windows = 0

            if self.bad_windows >= 2:
                self.mirroring = True
                self.start_time = now
                self.bad_windows = 0
                self.good_windows = 0
                return "ENABLE MIRROR"

            if self.bad_windows:
                return "SUSPECTED ANOMALY"

            return "NORMAL"

        else:

            if loss < self.recovery_threshold:
                self.good_windows += 1
            else:
                self.good_windows = 0

            elapsed = now - self.start_time

            if (self.good_windows >= 3 and
                    elapsed >= self.minimum_duration):
                self.mirroring = False
                self.good_windows = 0
                self.start_time = None
                return "DISABLE MIRROR"

            if self.good_windows:
                return "RECOVERING"

            return "MIRROR ACTIVE"


if __name__ == "__main__":

    detector = AnomalyDetector()

    samples = [0, 0, 5, 0, 10, 20, 30, 0, 0, 0, 0]

    print("=" * 58)
    print("ADAPTIVE MONITORING - ALGORITHM TEST")
    print("SIMULATED INPUT DATA")
    print("=" * 58)

    print("Time   Loss      Status")

    for index, loss in enumerate(samples):

        now = index * 2
        status = detector.update(loss, now)

        print(f"{now:3}s   {loss:5.1f}%    {status}")

    print("=" * 58)
    print("ALGORITHM TEST COMPLETED")
