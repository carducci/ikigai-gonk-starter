"""Against a REAL gonk: a scratch one this test starts, on the port the kernel picks, and
stops by PID.

Skipped unless `ikigai-gonk` and `ikigai` are both on PATH. CI has neither (gonk builds
RocksDB from source and is not on crates.io), so there it skips and says why; on a machine
with both installed it runs as part of `just gates`.

The scratch gonk keeps everything in a temporary directory: its own config home, data home
and socket, HTTP bound on port 0 so the kernel picks a free one and the banner names it, and
no backups. It never touches a gonk already running on the machine.
"""

from __future__ import annotations

import contextlib
import io
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from support import ROOT, gonk, harness, load_hook, scratch_repo

GONK = shutil.which("ikigai-gonk")
IKIGAI = shutil.which("ikigai")
# Ports a live service may hold: gonk's HTTP and QUIC door (1062), 1060 (gonk's port before
# 2026-10-12, and a registered port other services use) and a QUIC peer (4433). A scratch gonk
# never takes one of these.
LIVE_PORTS = {1060, 1062, 4433}


def free_quic_port() -> int:
    """A port free on UDP, for gonk's QUIC door — the one port still picked here.

    gonk's QUIC door binds inside its transport and never reports the address it got (ledger
    1027), so a child told `--quic-bind 127.0.0.1:0` would listen where nothing can find it.
    HTTP is NOT picked this way: the child binds port 0 and the banner names the port the
    kernel gave it (ledger 1223), so no released port races another process for the time gonk
    takes to open its store."""
    for _ in range(50):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
            udp.bind(("0.0.0.0", 0))
            port = udp.getsockname()[1]
        if port in LIVE_PORTS:
            continue
        return port
    raise RuntimeError("no free port")


def banner_port(log: str) -> int | None:
    """The port the banner's `http` line names: `  http    http://{host}:{port}/ — …`.

    gonk binds the HTTP door BEFORE it prints this line, so the port it names is the one
    really bound, even when `--port 0` asked the kernel to choose (ledger 1223)."""
    for line in log.splitlines():
        if line.strip().startswith("http "):
            match = re.search(r"http://[^/]+:(\d+)/", line)
            if match:
                return int(match.group(1))
    return None


class ScratchGonk:
    """One gonk in a temporary directory. A Unix socket path must fit in 104 bytes, so the
    directory is a short one under /tmp rather than the system's long temporary path."""

    def __init__(self, quic: bool):
        self.dir = Path(tempfile.mkdtemp(prefix="gks", dir="/tmp"))
        self.quic = quic
        # HTTP is bound on port 0 and the port the kernel gave is read from the banner (ledger
        # 1223). QUIC's port is still picked and handed over: gonk's transport binds it and
        # never reports the address it got (ledger 1027), so a child told `:0` would listen
        # where nothing can find it.
        self.quic_port = free_quic_port() if quic else None
        self.http_port = None
        self.config_home = self.dir / "cfg"
        self.socket = self.dir / "g.sock"
        self.proc = None

    def add_client(self, name: str, ledger: str, worker: bool = False) -> str:
        """Enroll a QUIC client, a writer of `ledger` or (`worker`) under the narrower worker
        grant; answer the principal gonk printed for it."""
        grant = ["--worker", ledger] if worker else ["--ledger", f"{ledger}=write"]
        out = subprocess.run(
            [GONK, "client", "add", name, *grant]
            + ["--port", str(self.quic_port), "--config-home", str(self.config_home)],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        return re.search(r"principal\s+(\S+)", out).group(1)

    def bundle(self, name: str) -> Path:
        return self.config_home / "gonk" / "quic" / "clients" / name

    def start(self) -> None:
        argv = [GONK, "--config-home", str(self.config_home), "--data-home", str(self.dir / "d")]
        # Port 0: the kernel picks a free HTTP port and the banner names it, so no port is
        # released here for another process to take before gonk binds it (ledger 1223).
        argv += ["--port", "0", "--socket", str(self.socket), "--no-backup"]
        if self.quic:
            argv += ["--quic-bind", f"127.0.0.1:{self.quic_port}"]
        else:
            argv.append("--no-quic")
        self.log = (self.dir / "gonk.log").open("w")
        self.proc = subprocess.Popen(argv, stdout=self.log, stderr=subprocess.STDOUT)
        deadline = time.monotonic() + 60
        probe = gonk.Ikigai(gonk.Target(socket=str(self.socket)))
        while time.monotonic() < deadline:
            if self.proc.poll() is not None:
                raise RuntimeError(f"scratch gonk exited: {(self.dir / 'gonk.log').read_text()}")
            if self.http_port is None:
                self.http_port = banner_port((self.dir / "gonk.log").read_text())
            if self.http_port is not None and self.socket.exists():
                if probe.run("source urn:gk:iki:ledger:ledgers").ok:
                    return
            time.sleep(0.2)
        raise RuntimeError("scratch gonk did not answer within 60s")

    def stop(self) -> None:
        if self.proc is not None and self.proc.poll() is None:
            self.proc.terminate()  # by PID: this process, and only this one
            try:
                self.proc.wait(timeout=20)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
        if getattr(self, "log", None):
            self.log.close()
        shutil.rmtree(self.dir, ignore_errors=True)


def offers_scripts(target: gonk.Target) -> bool:
    """Whether the gonk under test mounts ikigai-script (`urn:script:`).

    Asked directly rather than through the tool's own `offered`, so a test cannot agree with a
    tool that misreads the answer. A gonk from before the mount refuses the catalog naming
    `no endpoint resolved`; any other failure is not an answer either way and stops the test."""
    answer = gonk.Ikigai(target).run("source urn:gk:script:catalog")
    if answer.ok:
        return True
    if "no endpoint resolved for urn:script:catalog" in answer.text():
        return False
    raise RuntimeError(f"could not ask the scratch gonk about urn:script: {answer.text()}")


def tsv_rows(text: str) -> list[str]:
    """A tab-separated answer's rows, without the header and the CLI's `[…]` trailer."""
    rows = [ln for ln in text.splitlines() if ln and not ln.startswith("[")]
    return rows[1:]


def script_result(target: gonk.Target, name: str, **params: str) -> list[str]:
    """Run a published script as a read (`urn:script:{name}:result`), answering its rows."""
    args = " ".join(f"{k}={v}" for k, v in params.items())
    command = f"source urn:gk:script:{name}:result {args} as=text/tab-separated-values"
    answer = gonk.Ikigai(target).run(command)
    assert answer.ok, answer.text()
    return tsv_rows(answer.out)


def graph_select(target: gonk.Target, query: Path, ledger: str, **params: str) -> list[str]:
    """Run a saved query through gonk's store as ikigai-script would, answering its rows.

    For a gonk without `urn:script:`, this does by hand what a published query's `:result`
    does: `LEDGER` replaced by the ledger, the `# @param` block dropped, each parameter bound
    to a literal (ikigai-script binds terms in the algebra; for a string in a FILTER the two
    agree), and the graphs it names given to the store's graph-select door. On a gonk with it,
    the test asks both and requires the same rows."""
    lines = [ln for ln in query.read_text().splitlines() if not ln.lstrip().startswith("#")]
    text = "\n".join(lines).replace("LEDGER", ledger)
    for name, value in params.items():
        text = text.replace(f"?{name}", "'" + value + "'")
    quoted = text.replace("\\", "\\\\").replace('"', '\\"')
    graph = f"urn:iki:ledger:graph:{ledger}"
    command = (
        f"source urn:gk:iki:store:graph-select graph={graph} "
        f'as=text/tab-separated-values query="{quoted}"'
    )
    answer = gonk.Ikigai(target).run(command)
    assert answer.ok, answer.text()
    return tsv_rows(answer.out)


def tool(repo: Path, *argv: str) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = gonk.main(["--repo", str(repo), *argv])
    return code, out.getvalue()


class TheBannerPort(unittest.TestCase):
    """`banner_port` reads the port gonk really bound from the startup banner (ledger 1223).

    Hermetic: a banner line, no gonk, so it runs in CI where the integration tests skip."""

    def test_it_reads_the_http_lines_url_whatever_host(self):
        line = "  http    http://localhost:40333/ — loopback (127.0.0.1:0); anonymous\n"
        self.assertEqual(banner_port(line), 40333)
        self.assertEqual(banner_port("  http    http://127.0.0.2:1070/ — loopback\n"), 1070)
        self.assertEqual(banner_port("  http    http://[::1]:1062/ — loopback\n"), 1062)

    def test_it_answers_none_before_the_line_appears(self):
        self.assertIsNone(banner_port("ikigai-gonk 0.1.0 — holding the store\n"))
        self.assertIsNone(banner_port(""))


@unittest.skipUnless(
    GONK and IKIGAI,
    "needs `ikigai-gonk` and `ikigai` on PATH to start a scratch gonk (CI has neither: gonk "
    "is installed from git and builds RocksDB; run `just gates` where both are installed)",
)
class AgainstARealGonk(unittest.TestCase):
    def test_the_banner_names_the_port_the_kernel_bound(self):
        """The scratch gonk binds HTTP port 0 and the banner names the port it got.

        Ledger 1223: the starter used to bind a port, release it and hand the number to gonk,
        so anything that took that port in between made gonk fail with `Address already in
        use`. Nothing is released now — gonk binds `:0` and prints the port it bound, which is
        the one this test then dials. (On macOS the port thief is a child spawned between
        socket() and FD_CLOEXEC that inherits the listener; here the property tested is that
        the named port really answers.)"""
        g = ScratchGonk(quic=False)
        self.addCleanup(g.stop)
        g.start()
        self.assertIsNotNone(g.http_port, (g.dir / "gonk.log").read_text())
        self.assertNotIn(g.http_port, LIVE_PORTS)
        # The banner's number is the port really bound: a TCP connection to it completes.
        with socket.create_connection(("127.0.0.1", g.http_port), timeout=10):
            pass

    def test_the_whole_loop_over_the_socket(self):
        g = ScratchGonk(quic=False)
        self.addCleanup(g.stop)
        g.start()
        one, two = scratch_repo(self), scratch_repo(self)
        sock = str(g.socket)

        code, out = tool(one, "init", "--ledger", "acme", "--socket", sock, "--holder", "one")
        self.assertEqual(code, 0, out)
        self.assertIn("holds nothing yet", out)
        # init reports `urn:script:` as the gonk under test has it: offered by a gonk that
        # mounts ikigai-script, absent from one from before the mount.
        if offers_scripts(gonk.Target(socket=sock)):
            self.assertRegex(out, r"ok\s+scripts\s+gonk offers `urn:script:catalog`")
            self.assertNotRegex(out, r"absent\s+scripts")
        else:
            self.assertRegex(out, r"absent\s+scripts")
        code, out = tool(two, "init", "--ledger", "acme", "--socket", sock, "--holder", "two")
        self.assertEqual(code, 0, out)

        code, out = tool(one, "file", "Lend a book", "--priority", "1")
        self.assertEqual(code, 0, out)
        self.assertTrue(out.startswith("acme#1 "), out)
        code, out = tool(one, "init")
        self.assertIn("`acme` holds 1 item(s), 1 open", out)

        # Tree one claims on a one-second lease; tree two is refused while it runs.
        code, out = tool(one, "claim", "1", "--lease", "1s")
        self.assertEqual(code, 0, out)
        self.assertIn("claimed by one until", out)
        hook = load_hook()
        edit = {"tool_name": "Edit", "tool_input": {"file_path": str(one / "artifacts" / "x")}}
        self.assertEqual(hook.decide(edit), (0, ""))
        code, out = tool(two, "claim", "1")
        self.assertEqual(code, 1, out)
        self.assertIn("already claimed by one", out)

        # The lease runs out: not free, but no longer good for writing in tree one.
        time.sleep(1.5)
        code, out = tool(one, "status")
        self.assertEqual(code, 1, out)
        self.assertIn("ran out", out)
        self.assertEqual(hook.decide(edit)[0], 2)
        code, out = tool(two, "claim", "1")
        self.assertEqual(code, 1, out)
        self.assertIn("takeover=true from=one", out)

        # Tree two takes it over; tree one is told its claim is gone.
        code, out = tool(two, "claim", "1", "--takeover-from", "one")
        self.assertEqual(code, 0, out)
        self.assertIn("taken over from one by two", out)
        code, out = tool(one, "status")
        self.assertIn("held by `two`", out)

        # The worker reports; the dispatcher closes.
        url = "https://github.com/example/library/pull/1"
        code, out = tool(two, "report", "1", "--evidence", url)
        self.assertEqual(code, 0, out)
        self.assertIn("released", out)
        (one / ".gonk" / "state" / "claim.toml").unlink()
        code, out = tool(one, "close", "1", "--evidence", url)
        self.assertEqual(code, 0, out)
        self.assertIn("closed acme#1 (done)", out)
        code, out = tool(one, "next")
        self.assertIn("nothing is ready", out)

    def test_a_release_note_reaches_the_item(self):
        # Ledger item 1229: a note piped to the claim's DELETE never reached the ledger.
        g = ScratchGonk(quic=False)
        self.addCleanup(g.stop)
        g.start()
        one = scratch_repo(self)
        code, out = tool(
            one, "init", "--ledger", "acme", "--socket", str(g.socket), "--holder", "one"
        )
        self.assertEqual(code, 0, out)
        code, out = tool(one, "file", "Will not finish")
        self.assertEqual(code, 0, out)
        code, out = tool(one, "claim", "1")
        self.assertEqual(code, 0, out)
        code, out = tool(one, "release", "--note", "blocked on the schema change")
        self.assertEqual(code, 0, out)
        self.assertIn("released", out)
        self.assertFalse((one / ".gonk" / "state" / "claim.toml").exists())
        cfg = gonk.load(one)
        item, err = gonk.item_json(cfg, gonk.Ikigai(gonk.Target(socket=str(g.socket))), 1)
        self.assertIsNone(err)
        self.assertIsNone(item["claim"])
        self.assertEqual([c["text"] for c in item["comments"]], ["blocked on the schema change"])

    def test_a_machine_identity_over_quic(self):
        g = ScratchGonk(quic=True)
        self.addCleanup(g.stop)
        principal = g.add_client("worker", "acme")
        g.start()
        repo = scratch_repo(self)
        args = ["init", "--ledger", "acme", "--holder", "worker"]
        args += ["--quic", f"quic://127.0.0.1:{g.quic_port}", "--cert-dir", str(g.bundle("worker"))]
        code, out = tool(repo, *args)
        self.assertEqual(code, 0, out)
        # The identity init computes is the one gonk enrolled, named as gonk mints it now. A
        # gonk from before ikigai-gonk PR 126 prints the older spelling of the same machine, so
        # the two are compared by fingerprint (both spellings name one client to gonk).
        [identity] = re.findall(r"identity\s+(\S+) \(from ", out)
        fingerprint = re.fullmatch(r"urn:iki:(?:host:)?gonk:client:([0-9a-f]+)", principal)
        self.assertIsNotNone(fingerprint, principal)
        self.assertEqual(identity, gonk.client_iri(fingerprint.group(1)))
        self.assertIn("ikigai-gonk client add worker --cert client.crt --ledger acme=write", out)

        code, out = tool(repo, "file", "Run unattended")
        self.assertEqual(code, 0, out)
        code, out = tool(repo, "claim", "1")
        self.assertEqual(code, 0, out)
        cfg = gonk.load(repo)
        item, err = gonk.item_json(cfg, gonk.Ikigai(cfg.target), 1)
        self.assertIsNone(err)
        self.assertEqual(item["claim"]["holder"], "worker")
        self.assertEqual(item["claim"]["kind"], "machine")
        self.assertEqual(item["author"], principal)

    def test_the_library_sample_end_to_end(self):
        """Generate the sample, point it at a scratch gonk, file each change as one story
        (twice: the second files nothing), ask next, claim, ask the saved queries, and run the
        generated repository's own tests."""
        g = ScratchGonk(quic=False)
        self.addCleanup(g.stop)
        g.start()
        tmp = Path(tempfile.mkdtemp(prefix="gonk-sample-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        repo = tmp / "library"
        made = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "new.py"), str(repo), "--target", "python"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(made.returncode, 0, made.stdout + made.stderr)

        args = ["init", "--ledger", "library", "--socket", str(g.socket), "--holder", "me"]
        code, out = tool(repo, *args)
        self.assertEqual(code, 0, out)
        self.assertIn("2 change(s) in flight (add-holds, cap-late-fees), 8 open task(s)", out)
        self.assertIn("file --key story:library:<change>", out)
        # The sample's four saved files (three queries, one plan): published by init when the
        # gonk under test mounts ikigai-script, ready but unpublished when it does not. The four
        # harness questions are never published (gonk's script ceiling reads ledgers only).
        target = gonk.Target(socket=str(g.socket))
        scripts = offers_scripts(target)
        saved = [
            "library-open-items-for-artifact",
            "library-open-work-by-change",
            "library-requirements-with-open-work",
            "library-next-for-artifact",
        ]
        self.assertRegex(out, r"note\s+harness\s+4 harness question\(s\) in \.gonk/queries/")
        self.assertNotIn("library-harness-", out)
        if scripts:
            self.assertRegex(out, r"ok\s+scripts\s+published 4: ")
            self.assertNotIn("was refused", out)
            self.assertNotIn("ready but unpublished", out)
            catalog = gonk.Ikigai(target).run("source urn:gk:script:catalog")
            self.assertTrue(catalog.ok, catalog.text())
            for name in saved:
                self.assertIn(f"urn:script:{name}", out)
                self.assertRegex(catalog.out, rf"urn:script:{name}\s+published\s")
        else:
            self.assertIn("4 saved here are ready but unpublished", out)

        # A change is one story (seed-retired): seed refuses and files nothing, and each change
        # is filed once with `file`, keyed by the change, so a second filing files nothing.
        code, out = tool(repo, "seed")
        self.assertEqual(code, 2, out)
        self.assertIn("file --key story:<ledger>:<change>", out)
        stories = [
            ("add-holds", "artifact:service,artifact:cli", "a place in line for a title"),
            ("cap-late-fees", "artifact:service", "late fees capped at ten dollars"),
        ]
        for number, (change, artifacts, outcome) in enumerate(stories, 1):
            key, labels = f"story:library:{change}", f"story,change:{change},{artifacts}"
            code, out = tool(repo, "file", f"{change}: {outcome}", "--key", key, "--labels", labels)
            self.assertEqual(code, 0, out)
            self.assertRegex(out, rf"^library#{number} ")
            self.assertNotIn("existing", out)
        again = ["add-holds: again", "--key", "story:library:add-holds", "--labels", "story"]
        code, out = tool(repo, "file", *again)
        self.assertEqual(code, 0, out)
        self.assertRegex(out, r"^library#1 \S+ existing open")

        cfg = gonk.load(repo)
        item, err = gonk.item_json(cfg, gonk.Ikigai(cfg.target), 1)
        self.assertIsNone(err)
        self.assertEqual(item["key"], "story:library:add-holds")
        self.assertEqual(
            item["labels"], ["artifact:cli", "artifact:service", "change:add-holds", "story"]
        )

        # next: one story per change, both ready; the tasks are no items of their own.
        code, out = tool(repo, "next")
        self.assertEqual(code, 0, out)
        self.assertIn("ready: 2   excluded: 0", out)
        ranked = re.findall(r"^ ?\d+\. (library#\d+) ", out, re.MULTILINE)
        self.assertEqual(sorted(ranked), ["library#1", "library#2"], out)
        self.assertNotIn("[uncacheable]", out)  # the CLI's cache trailer is not gonk's answer
        code, out = tool(repo, "claim", "2")
        self.assertEqual(code, 0, out)
        code, out = tool(repo, "status")
        self.assertEqual(code, 0, out)
        self.assertIn("held by `me`", out)

        # The saved queries, against the stories filed. Published, each runs as a read at
        # its own `:result` and must answer what the by-hand route through the store answers;
        # unpublished, the by-hand route is the only one.
        queries = repo / ".gonk" / "queries"

        def ask(stem: str, **params: str) -> list[str]:
            by_hand = graph_select(cfg.target, queries / f"{stem}.rq", "library", **params)
            if scripts:
                published = script_result(cfg.target, f"library-{stem}", **params)
                self.assertEqual(published, by_hand, stem)
            return by_hand

        rows = ask("open-items-for-artifact", artifact="cli")
        self.assertEqual(len(rows), 1, rows)  # add-holds touches the cli; cap-late-fees does not
        rows = ask("open-items-for-artifact", artifact="service")
        self.assertEqual(len(rows), 2, rows)
        self.assertTrue(any(r.endswith('"me"') for r in rows), rows)  # item 2's holder
        rows = ask("open-work-by-change")
        self.assertEqual([r.split("\t")[0] for r in rows], ['"add-holds"', '"cap-late-fees"'])

        # Closing one story leaves the other, claimed above, not offered.
        code, out = tool(repo, "close", "1", "--evidence", "https://example.com/pull/1")
        self.assertEqual(code, 0, out)
        code, out = tool(repo, "next")
        self.assertEqual(code, 0, out)
        ranked = re.findall(r"^ ?\d+\. (library#\d+) ", out, re.MULTILINE)
        self.assertEqual(ranked, [], out)
        self.assertRegex(out, r"library#2:? claimed by me")

        done = subprocess.run(
            [sys.executable, "scripts/test.py"], cwd=repo, capture_output=True, text=True
        )
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def test_the_harness_loaded_and_asked(self):
        """Two working trees of one generated repository fire sensors against a real ledger
        (holding the ledger's refusal wording to the words `fire_claim_refusal` matches), each
        loads its harness and firings into gonk, and the four questions answer from both."""
        g = ScratchGonk(quic=False)
        self.addCleanup(g.stop)
        g.start()
        tmp = Path(tempfile.mkdtemp(prefix="gonk-harness-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        one = tmp / "library"
        made = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "new.py"), str(one), "--target", "python"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(made.returncode, 0, made.stdout + made.stderr)
        two = tmp / "library-2"
        shutil.copytree(one, two)
        sock = str(g.socket)
        for repo, holder in [(one, "one"), (two, "two")]:
            code, out = tool(
                repo, "init", "--ledger", "library", "--socket", sock, "--holder", holder
            )
            self.assertEqual(code, 0, out)

        # Real refusals, recorded: the ledger's own wording is what fire_claim_refusal reads.
        self.assertEqual(tool(one, "file", "Lend a book")[0], 0)
        self.assertEqual(tool(one, "claim", "1", "--lease", "1s")[0], 0)
        self.assertEqual(tool(two, "claim", "1")[0], 1)
        self.assertEqual(tool(two, "claim", "1", "--takeover-from", "one")[0], 1)
        time.sleep(1.5)
        self.assertEqual(tool(two, "claim", "1")[0], 1)
        self.assertEqual(tool(one, "report", "1")[0], 2)  # no evidence
        fired_two = [f.control for f in harness.read_firings(two).firings]
        self.assertEqual(
            fired_two, ["claim-held-by-another", "takeover-refused", "claim-lease-expired"]
        )
        self.assertEqual(
            [f.control for f in harness.read_firings(one).firings], ["evidence-required"]
        )

        code, out = tool(one, "harness")
        self.assertEqual(code, 0, out)
        self.assertIn("1 firing(s) in this tree", out)
        self.assertRegex(out, r"loaded:  updated <urn:iki:harness:graph:library>: \+\d+ -0 quads")
        code, out = tool(two, "harness")
        self.assertEqual(code, 0, out)
        # A second load of the same tree changes nothing: a firing's IRI is its log and seq.
        code, again = tool(two, "harness")
        self.assertEqual(code, 0, again)

        def section(text: str, name: str) -> str:
            return text.split(f"\n{name}: ", 1)[1].split("\n\nharness-", 1)[0]

        by_control = section(again, "harness-firings-by-control")
        for control in [
            "evidence-required",
            "claim-held-by-another",
            "takeover-refused",
            "claim-lease-expired",
        ]:
            self.assertRegex(by_control, rf"ctl:{control}\s.*\sRefusal\s+1\s", control)
        never = section(again, "harness-sensors-never-fired")
        # This tree runs no worker (.gonk/worker.toml is absent), so its sensors are honestly
        # named not wired rather than read as quiet: the graph tells the two apart now.
        self.assertRegex(never, r"ctl:worker-claim-lost\s.*\sno\s+not wired")
        self.assertRegex(never, r"ctl:edit-without-live-claim\s.*\sno\s+not wired")
        self.assertNotIn("ctl:evidence-required", never)
        self.assertNotIn("NO TEST", never)
        unchecked = section(again, "harness-guides-without-sensor")
        self.assertIn("guide:reproduce-before-fix", unchecked)
        self.assertNotIn("guide:a-claim-is-a-fence", unchecked)
        unstated = section(again, "harness-sensors-without-guide")
        self.assertIn("ctl:reject-needs-reason", unstated)
        self.assertNotIn("ctl:evidence-required", unstated)

        # Why the questions are not published: gonk holds every script run to a ceiling of
        # ledger reads, the owner's too. Published by hand, one is refused naming the graph.
        # When gonk's ceiling admits the harness graph this fails, and `init` should publish them.
        target = gonk.Target(socket=sock)
        if offers_scripts(target):
            text = (one / ".gonk" / "queries" / "harness-firings-by-control.rq").read_text()
            name = "probe-harness-firings-by-control"
            published = gonk.Ikigai(target).run(
                f"sink urn:gk:script:{name} language=sparql",
                stdin=text.replace("LEDGER", "library"),
            )
            self.assertTrue(published.ok, published.text())
            ran = gonk.Ikigai(target).run(f"source urn:gk:script:{name}:result")
            self.assertFalse(ran.ok, ran.text())
            self.assertIn("urn:cap:store:read:graph:urn:iki:harness:graph:library", ran.text())


if __name__ == "__main__":
    unittest.main()
