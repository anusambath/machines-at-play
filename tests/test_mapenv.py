import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "lib"))
import mapenv  # noqa: E402

MAPENV = str(REPO / "lib" / "mapenv.py")


class MapenvTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env_file = Path(self.tmp.name) / "test.env"

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, text):
        self.env_file.write_text(text, encoding="utf-8")

    def base_env(self, **kw):
        env = {"HOME": "/home/tester", "MAP_ENV_FILE": str(self.env_file)}
        env.update(kw)
        return env

    def test_precedence_env_over_dotenv_over_default(self):
        self.write("DUO_WORLD_PORT=9090\nDUO_LITELLM_PORT=4100\n")
        env = self.base_env(DUO_WORLD_PORT="7070")
        v = mapenv.load(environ=env)
        self.assertEqual(v["DUO_WORLD_PORT"], "7070")      # environment
        self.assertEqual(v["DUO_LITELLM_PORT"], "4100")    # .env
        self.assertEqual(v["MAP_AWS_REGION"], "us-east-1")  # default
        self.assertEqual(env["DUO_LITELLM_PORT"], "4100")  # exported

    def test_empty_env_value_counts_as_set(self):
        self.write("MP_WINDOWS_COPY_DIR=/somewhere\n")
        env = self.base_env(MP_WINDOWS_COPY_DIR="")
        v = mapenv.load(environ=env)
        self.assertEqual(v["MP_WINDOWS_COPY_DIR"], "")
        self.assertTrue(mapenv.explicit("MP_WINDOWS_COPY_DIR", environ=env))

    def test_comments_quotes_spaces(self):
        self.write(
            "# a comment\n"
            "\n"
            "MAP_AWS_EXE=/mnt/c/Program Files/Amazon/aws.exe\n"
            "MAP_AWS_REGION=\"eu-west-1\"\n"
            "MAP_BEDROCK_PROFILE='prof # not a comment'\n"
            "DUO_KEEP_AWAKE=0   # trailing comment\n"
            "export MP_MODEL=m1\n"
        )
        v = mapenv.load(environ=self.base_env())
        self.assertEqual(v["MAP_AWS_EXE"], "/mnt/c/Program Files/Amazon/aws.exe")
        self.assertEqual(v["MAP_AWS_REGION"], "eu-west-1")
        self.assertEqual(v["MAP_BEDROCK_PROFILE"], "prof # not a comment")
        self.assertEqual(v["DUO_KEEP_AWAKE"], "0")
        self.assertEqual(v["MP_MODEL"], "m1")

    def test_expansion(self):
        self.write("DUO_RUNS_ROOT=${MAP_REPO}/r2\nCLAWBLOX_REAL=$HOME/bin/cb\n")
        v = mapenv.load(environ=self.base_env())
        self.assertEqual(v["MAP_REPO"], str(REPO))
        self.assertEqual(v["DUO_RUNS_ROOT"], f"{REPO}/r2")
        self.assertEqual(v["DUO_BRANCH_SOURCE"], f"{REPO}/r2/runs/session_10")
        self.assertEqual(v["CLAWBLOX_REAL"], "/home/tester/bin/cb")
        self.assertEqual(v["DUO_HOME"], f"{REPO}/experiments/two-agents")

    def test_idempotent(self):
        self.write("MP_MODEL=m2\n")
        env = self.base_env()
        a = mapenv.load(environ=env)
        b = mapenv.load(environ=env)
        self.assertEqual(a, b)
        self.assertFalse(mapenv.explicit("MP_MODEL", environ=env))

    def test_override_after_load_is_explicit(self):
        self.write("")
        env = self.base_env()
        mapenv.load(environ=env)
        self.assertFalse(mapenv.explicit("MP_RUNS", environ=env))
        env["MP_RUNS"] = "/tmp/other-runs"  # e.g. MP_RUNS=... mp.sh from a shell that sourced env.sh
        mapenv.load(environ=env)
        self.assertTrue(mapenv.explicit("MP_RUNS", environ=env))
        self.assertFalse(mapenv.explicit("MP_MODEL", environ=env))

    def test_shell_roundtrip(self):
        self.write("MAP_AWS_EXE=/mnt/c/Program Files/x's/aws.exe\n")
        env = dict(os.environ, MAP_ENV_FILE=str(self.env_file))
        env.pop("MAPENV_EXPLICIT", None)
        env.pop("MAP_AWS_EXE", None)
        script = f'eval "$(python3 {MAPENV} --shell)"; printf %s "$MAP_AWS_EXE"'
        out = subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, check=True)
        self.assertEqual(out.stdout, "/mnt/c/Program Files/x's/aws.exe")

    def test_explicit_across_subprocess(self):
        self.write("")
        env = dict(os.environ, MAP_ENV_FILE=str(self.env_file), MP_RUNS="/tmp/explicit-runs")
        env.pop("MAPENV_EXPLICIT", None)
        env.pop("MP_MODEL", None)
        child = Path(self.tmp.name) / "child.py"
        child.write_text(
            f"import sys; sys.path.insert(0, {str(REPO / 'lib')!r})\n"
            "import mapenv\n"
            "print(mapenv.explicit('MP_RUNS'), mapenv.explicit('MP_MODEL'))\n")
        parent = Path(self.tmp.name) / "parent.py"
        parent.write_text(
            f"import sys, subprocess; sys.path.insert(0, {str(REPO / 'lib')!r})\n"
            "import mapenv\n"
            "mapenv.load()\n"
            f"subprocess.run([sys.executable, {str(child)!r}], check=True)\n")
        out = subprocess.run([sys.executable, str(parent)], env=env, capture_output=True, text=True, check=True)
        self.assertEqual(out.stdout.strip(), "True False")


if __name__ == "__main__":
    unittest.main()
