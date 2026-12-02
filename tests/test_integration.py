"""Independent checks of the exported job ledger and end-to-end parallel results."""
import csv
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def rows(path):
    with Path(path).open() as f:
        return list(csv.DictReader(f))


class Integration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.temp.name)
        cls.env = dict(os.environ, OMP_DYNAMIC="FALSE", OMP_NUM_THREADS="2")
        cls.base = ["--nx", "24", "--ny", "16", "--dt", "1", "--seed", "7", "--seed-count", "2"]
        for threads in (1, 2):
            subprocess.run([str(ROOT / "build/heatshift"), *cls.base,
                            "--threads", str(threads), "--out", str(cls.out / str(threads))],
                           check=True, env=cls.env, stdout=subprocess.DEVNULL)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_job_conservation_capacity_and_deadlines(self):
        summary = rows(self.out / "1/summary.csv")
        self.assertEqual(len(summary), 18)
        reference = {}
        for row in summary:
            directory = self.out / f"1/seed_{row['seed']}" / f"{row['scenario']}_{row['policy']}"
            jobs = rows(directory / "jobs.csv")
            self.assertEqual(len(jobs), 420)
            self.assertEqual({int(j['id']) for j in jobs}, set(range(420)))
            workload = [(j['id'], j['release_slot'], j['duration_slots'], j['deadline_slot']) for j in jobs]
            reference.setdefault(row['seed'], workload)
            self.assertEqual(reference[row['seed']], workload, "policies must receive identical work")
            occupied = set()
            duration_sum = 0
            for j in jobs:
                release, duration, deadline, start, finish, rack = [int(j[k]) for k in
                    ('release_slot', 'duration_slots', 'deadline_slot', 'start_slot', 'finish_slot', 'rack')]
                self.assertGreaterEqual(start, release)
                self.assertEqual(finish - start, duration)
                self.assertLessEqual(finish, 144)
                self.assertTrue(0 <= rack < 24)
                for slot in range(start, finish):
                    self.assertNotIn((rack, slot), occupied, "rack double-booked")
                    occupied.add((rack, slot))
                duration_sum += duration
            self.assertEqual(int(row['completed']), 420)
            actual_on_time = sum(int(j['finish_slot']) <= int(j['deadline_slot']) for j in jobs)
            self.assertEqual(int(row['on_time']), actual_on_time)
            self.assertEqual(int(row['missed_deadlines']), 420-actual_on_time)
            self.assertEqual(int(row['unfinished']), 0)
            expected = duration_sum * 1600 * 300 / 3.6e6
            self.assertAlmostEqual(float(row['work_kwh']), expected, places=8)
            self.assertAlmostEqual(float(row['it_kwh']), expected + 24 * .35 * 12, places=8)

    def test_trace_emissions_accounting(self):
        for row in rows(self.out / "1/summary.csv"):
            trace = rows(self.out / f"1/seed_{row['seed']}" / f"{row['scenario']}_{row['policy']}" / "trace.csv")
            independently_summed = sum((float(t['it_kw']) + float(t['cooling_kw'])) / 12
                                      * float(t['carbon_g_kwh']) / 1000 for t in trace)
            self.assertAlmostEqual(independently_summed, float(row['carbon_kg']), places=7)
            self.assertTrue(all(math.isfinite(float(t['peak_c'])) for t in trace))

    def test_full_openmp_results_equal(self):
        # Rank is excluded only from MPI comparisons; here every numeric field matches.
        self.assertEqual(rows(self.out / "1/summary.csv"), rows(self.out / "2/summary.csv"))
        for file in (self.out / "1/seed_7").glob("*/jobs.csv"):
            other = self.out / "2/seed_7" / file.parent.name / file.name
            self.assertEqual(file.read_bytes(), other.read_bytes())
        for file in (self.out / "1/seed_7").glob("*/frames.csv"):
            other = self.out / "2/seed_7" / file.parent.name / file.name
            self.assertEqual(file.read_bytes(), other.read_bytes())

    def test_compiled_serial_baseline_equal(self):
        subprocess.run([str(ROOT / 'build/heatshift_serial'), *self.base, '--no-traces',
                        '--out', str(self.out / 'serial')], check=True, stdout=subprocess.DEVNULL)
        self.assertEqual(rows(self.out / '1/summary.csv'), rows(self.out / 'serial/summary.csv'))

    @unittest.skipUnless(shutil.which('mpirun') and (ROOT / 'build/heatshift_mpi').exists(), 'build MPI target to enable')
    def test_mpi_task_coverage_and_equality(self):
        env = dict(self.env, OMPI_ALLOW_RUN_AS_ROOT="1", OMPI_ALLOW_RUN_AS_ROOT_CONFIRM="1")
        for ranks in (2, 4):
            out = self.out / f"mpi{ranks}"
            subprocess.run(['mpirun', '--oversubscribe', '--bind-to', 'none', '-n', str(ranks),
                            str(ROOT / 'build/heatshift_mpi'), *self.base, '--threads', '2',
                            '--out', str(out)], check=True, env=env, stdout=subprocess.DEVNULL)
            serial, parallel = rows(self.out / '1/summary.csv'), rows(out / 'summary.csv')
            self.assertEqual(len(parallel), 18)
            for task, (a, b) in enumerate(zip(serial, parallel)):
                self.assertEqual(int(b['rank']), task % ranks)
                self.assertEqual({k: v for k, v in a.items() if k != 'rank'},
                                 {k: v for k, v in b.items() if k != 'rank'})
            for file in (self.out / '1/seed_7').glob('*/jobs.csv'):
                self.assertEqual(file.read_bytes(), (out / 'seed_7' / file.parent.name / file.name).read_bytes())

    def test_invalid_inputs_fail(self):
        for args in (['--dt', '999'], ['--threads', '0'], ['--nx', '-1'], ['--unknown'], ['--seed-count', '0']):
            result = subprocess.run([str(ROOT / 'build/heatshift'), *args, '--out', str(self.out / 'bad')],
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.assertNotEqual(result.returncode, 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
