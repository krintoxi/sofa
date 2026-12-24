"""EdgeFlash's release (sofa-box-imager): a new version's zip goes on, the version before it stays so that a download
link from a few minutes earlier still works, and older ones go. The workflow's own publishing step is run here, with a
stand-in for GitHub's `gh` that keeps the release's files in a folder."""
import os
import re
import shutil
import subprocess
import tempfile
import textwrap
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(HERE, "imager", "scripts", "old-zips.sh")
WORKFLOW = os.path.join(HERE, ".github", "workflows", "imager.yml")

FAKE_GH = r'''#!/bin/bash
# gh release view|create|upload|delete-asset|edit sofa-box-imager ..., with the files in $FAKE_RELEASE
set -e
echo "$*" >> "$FAKE_LOG"
case "$2" in
  view) if [ "${4:-}" = --json ]; then ls "$FAKE_RELEASE"; fi ;;
  upload) cp "$4" "$FAKE_RELEASE/" ;;
  delete-asset) cat >/dev/null; rm "$FAKE_RELEASE/$4" ;;
  create|edit) ;;
  *) exit 9 ;;
esac
'''


def zip_name(version):
    return "EdgeFlash-%s-mac-unsigned.zip" % version


@unittest.skipIf(os.name == "nt", "the release is made on GitHub's Macs, with bash")
class OldZips(unittest.TestCase):
    def gone(self, new, *names):
        r = subprocess.run(["bash", SCRIPT, new], input="".join(n + "\n" for n in names), capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.split()

    def test_the_version_before_stays_and_older_ones_go(self):
        self.assertEqual(self.gone(zip_name("0.8.2"), zip_name("0.8.1"), zip_name("0.8.2")), [])
        self.assertEqual(self.gone(zip_name("0.8.3"), zip_name("0.8.1"), zip_name("0.8.2"), zip_name("0.8.3")), [zip_name("0.8.1")])

    def test_versions_are_counted_not_spelled(self):
        self.assertEqual(self.gone(zip_name("0.10.0"), zip_name("0.10.0"), zip_name("0.8.1"), zip_name("0.9.0")), [zip_name("0.8.1")])

    def test_the_same_version_built_again_keeps_both(self):
        self.assertEqual(self.gone(zip_name("0.8.2"), zip_name("0.8.1"), zip_name("0.8.2")), [])

    def test_a_first_zip_and_an_empty_release(self):
        self.assertEqual(self.gone(zip_name("0.8.2"), zip_name("0.8.2")), [])
        self.assertEqual(self.gone(zip_name("0.8.2")), [])

    def test_a_build_taken_back_takes_the_higher_one_off(self):
        self.assertEqual(self.gone(zip_name("0.8.1"), zip_name("0.8.0"), zip_name("0.8.1"), zip_name("0.8.2")), [zip_name("0.8.2")])

    def test_anything_else_on_the_release_goes_as_before(self):
        self.assertEqual(self.gone(zip_name("0.8.2"), "Sofa-Box-Imager-0.5.0-mac.zip", zip_name("0.8.2"), "notes.txt"),
                         ["Sofa-Box-Imager-0.5.0-mac.zip", "notes.txt"])

    def test_a_wrong_name_deletes_nothing(self):
        r = subprocess.run(["bash", SCRIPT, "EdgeFlash.zip"], input=zip_name("0.8.1") + "\n", capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(r.stdout, "")


@unittest.skipIf(os.name == "nt", "the release is made on GitHub's Macs, with bash")
class PublishStep(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        self.release = os.path.join(self.dir, "release")
        for d in ("release", "bin", "imager/scripts", "imager/build"):
            os.makedirs(os.path.join(self.dir, d))
        shutil.copy(SCRIPT, os.path.join(self.dir, "imager", "scripts"))
        gh = os.path.join(self.dir, "bin", "gh")
        with open(gh, "w") as f:
            f.write(FAKE_GH)
        os.chmod(gh, 0o755)
        with open(WORKFLOW, encoding="utf-8") as f:
            step = f.read().split('- name: Publish it on the "sofa-box-imager" release (main only)', 1)[1]
        self.step = textwrap.dedent(re.search(r"\n        run: \|\n((?:          .*\n|\n)+)", step).group(1))

    def publish(self, version):
        build = os.path.join(self.dir, "imager", "build")
        shutil.rmtree(build)
        os.makedirs(build)
        with open(os.path.join(build, zip_name(version)), "w") as f:
            f.write("the app, " + version)
        with open(os.path.join(self.dir, "imager", "VERSION"), "w") as f:
            f.write(version + "\n")
        log = os.path.join(self.dir, "log")
        env = dict(os.environ, PATH=os.path.join(self.dir, "bin") + os.pathsep + os.environ["PATH"], BUILD="7",
                   GITHUB_SHA="0123456789abcdef", FAKE_RELEASE=self.release, FAKE_LOG=log)
        r = subprocess.run(["bash", "-e", "-c", self.step], cwd=self.dir, env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(log) as f:
            return f.read()

    def test_release_after_release(self):
        seen = []
        for v in ("0.8.1", "0.8.2", "0.8.2", "0.9.0", "0.10.0"):
            log = self.publish(v)
            seen.append(sorted(os.listdir(self.release)))
        self.assertEqual(seen, [[zip_name("0.8.1")],
                                [zip_name("0.8.1"), zip_name("0.8.2")],
                                [zip_name("0.8.1"), zip_name("0.8.2")],
                                [zip_name("0.8.2"), zip_name("0.9.0")],
                                sorted([zip_name("0.9.0"), zip_name("0.10.0")])])
        self.assertIn("EdgeFlash 0.10.0 for Mac (unsigned, build 7)", log.strip().splitlines()[-1])


if __name__ == "__main__":
    unittest.main()
