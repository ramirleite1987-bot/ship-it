"""Runs the patterns published in shared/pr-flow.md against sample lines.

They run through `grep -E`, as an agent would run them. Samples that look like
real credentials are assembled at run time so that no scanner flags this file.
"""
import re
import shutil
import subprocess
import unittest
from pathlib import Path

FLOW = (Path(__file__).resolve().parents[1] / "shared/pr-flow.md").read_text(encoding="utf-8")


def patterns(name):
    block = re.search(rf"^```{name}\n(.*?)^```", FLOW, re.M | re.S)
    return block[1].splitlines()


def hit(name, line, flags="-E"):
    args = ["grep", "-q", flags]
    for pattern in patterns(name):
        args += ["-e", pattern]
    result = subprocess.run(args, input=line + "\n", text=True, capture_output=True)
    if result.returncode > 1:
        raise AssertionError(f"grep rejected a pattern: {result.stderr}")
    return result.returncode == 0


SHAPES = {
    "AWS key": "AKIA" + "A1B2" * 4,
    "GitHub token": "gh" + "p_" + "a1B2" * 9,
    "GitHub fine-grained": "github" + "_pat_" + "a1B2" * 8,
    "sk- key": "sk" + "-proj-" + "a1B2" * 8,
    "Slack": "xo" + "xb-" + "123456789012-abc",
    "Google": "AI" + "za" + "a1B2c" * 7,
    "AWS temporary key": "ASIA" + "A1B2" * 4,
    "GitLab": "gl" + "pat-" + "a1B2" * 5,
    "npm": "np" + "m_" + "a1B2" * 9,
    "Stripe": "sk" + "_live_" + "a1B2" * 6,
    "SendGrid": "S" + "G." + "a1B2" * 5 + "." + "a1B2" * 10,
    "Slack webhook": "https://hooks.slack" + ".com/services/T0AB12/B0CD34/x",
    "PEM": "-----BEGIN RSA " + "PRIVATE KEY-----",
    "PEM without algorithm": "-----BEGIN " + "PRIVATE KEY-----",
    "JWT": "ey" + "JhbGciOiJIUzI1NiJ9" + ".ey" + "JzdWIiOiIxMjM0In0" + ".sig",
}
REVIEW = {
    "quoted password": 'password = "' + 'hunter2-real-one"',
    "JSON api key": '"api_key": "' + 'f3a9c1d2e4b5"',
    "upper case": "API_KEY='" + "f3a9c1d2e4b5'",
    "env line": "AWS_SECRET_ACCESS_" + "KEY=wJalrXUtnFEMIbPxRfiCY",
    "exported": "export DB_PASS" + "WORD=hunter2realone",
    "compose list": "      - POSTGRES_PASS" + "WORD=hunter2realone",
    "YAML unquoted": "  password" + ": hunter2realone",
    "suffix key": '"secret_' + 'key": "abcd1234efgh"',
    "typed constant": 'const apiKey: string = "' + 'f3a9c1d2e4b5"',
    "PHP array": "'password' => '" + "hunter2realone'",
    "value with dollar": 'password = "' + 'p4ss$word99"',
    "bearer header": 'headers = {"Authorization": "Bearer ' + 'abcdef0123456789abcd"}',
    "trailing comment": "JWT_SEC" + "RET=f3a9c1d2e4b5  # prod",
    "tab indent": "\tpass" + "word: hunter2realone",
    "npmrc": "//registry.npmjs.org/:_auth" + "Token=f3a9c1d2e4b5",
    "Dockerfile": "ENV API_" + "KEY f3a9c1d2e4b5",
    "command prefix": "API_" + "TOKEN=f3a9c1d2e4b5 npm publish",
    "connection string": 'cs = "Server=db;User Id=sa;Pass' + 'word=hunter2realone;"',
    "fallback value": 'process.env.DB_PASSWORD || "' + 'hunter2realone"',
    "default argument": 'os.getenv("DB_PASSWORD", "' + 'hunter2realone")',
    "index assignment": 'os.environ["API_KEY"] = "' + 'f3a9c1d2e4b5"',
    "Python annotation": 'password: str = "' + 'hunter2realone"',
    "URL without user": "redis://:" + "s3cr3tvalue@cache.internal",
    "URL with driver": "postgresql+psycopg2://app:" + "s3cr3tvalue@db/app",
    "database URL": "postgres://app:" + "s3cr3tvalue@db.internal/app",
}
for word in ("password", "passwd", "secret", "token", "api_key", "private_key", "access_key", "signing_key"):
    REVIEW[f"{word} quoted"] = f'{word} = "' + 'f3a9c1d2e4b5"'
    REVIEW[f"{word} bare"] = f"APP_{word.upper()}=" + "f3a9c1d2e4b5"
CLEAN = [
    'const fields = ["password", "newPassword", "email"]',
    "validates :password, 'required'",
    "http://localhost:8080 user@example.com",
    "git+ssh://git@github.com:org/repo",
    "const token = await getToken(user)",
    "if (!password) throw new AuthError()",
    "password: string;",
    'token = os.environ["API_TOKEN"]',
    "secret: ${{ secrets.DEPLOY_KEY }}",
    'apiKey: "${API_KEY}"',
    "Authorization: Bearer <token>",
    "https://example.com/path?x=1",
    "postgres://app:${DB_PASSWORD}@db/app",
    "  password: hashedPassword,",
    "  token: string",
    "def login(password: str) -> Token:",
    'type="password"',
    "risk-based-authentication-is-enabled-by-default",
]


@unittest.skipUnless(shutil.which("grep"), "needs grep")
class SecretPatternTest(unittest.TestCase):
    def test_known_shapes_stop_the_commit(self):
        for name, value in SHAPES.items():
            with self.subTest(name):
                self.assertTrue(hit("secret-shapes", f'+  const x = "{value}"'))

    def test_literal_assignments_are_reviewed(self):
        for name, line in REVIEW.items():
            with self.subTest(name):
                self.assertTrue(hit("secret-assignments", "+" + line, "-Ei"))

    def test_ordinary_auth_code_is_not_flagged(self):
        for line in CLEAN:
            with self.subTest(line):
                self.assertFalse(hit("secret-shapes", "+" + line))
                self.assertFalse(hit("secret-assignments", "+" + line, "-Ei"))


if __name__ == "__main__":
    unittest.main()
