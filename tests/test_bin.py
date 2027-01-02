import json, subprocess, time
from helpers import BIN, Case


class Send(Case):
    def test_sends_text_and_keeps_token_out_of_arguments(self):
        self.assertEqual(self.run_bin("send", "a & b=@c").returncode, 0)
        self.assertIn("text=a & b=@c", self.get("sent"))
        self.assertIn("chat_id=42", self.get("sent"))
        self.assertNotIn("TOKEN", self.get("sent"))
        self.assertIn("botTOKEN/sendMessage", self.get("url"))

    def test_failure_is_reported_and_logged(self):
        self.put("reply", '{"ok":false,"description":"nope"}')
        self.assertNotEqual(self.run_bin("send", "x").returncode, 0)
        self.assertIn("nope", self.get("log"))

    def test_missing_chat_id(self):
        self.put("chat", "")
        self.assertNotEqual(self.run_bin("send", "x").returncode, 0)
        self.assertEqual(self.get("sent"), "")


class Setup(Case):
    def updates(self, *ids):
        chats = ",".join('{"message":{"chat":{"id":%d,"type":"private"}}}' % i for i in ids)
        self.put("reply", '{"ok":true,"result":[%s]}' % chats)

    def test_stores_the_only_chat(self):
        self.updates(7, 7)
        self.assertEqual(self.run_bin("setup").returncode, 0)
        self.assertIn("tg-chat-id -w 7", self.get("stored"))

    def test_no_chat_or_several_chats_store_nothing(self):
        for ids in [(), (7, 8)]:
            self.updates(*ids)
            self.assertNotEqual(self.run_bin("setup").returncode, 0)
            self.assertEqual(self.get("stored"), "")


class Wait(Case):
    def start(self, **env):
        return subprocess.Popen([str(BIN), "wait", str(self.tty), "done"], env={**self.env, **env})

    def test_already_away_sends_at_once(self):
        self.run_bin("wait", str(self.tty), "done")
        self.assertIn("text=done", self.get("sent"))

    def test_sends_once_you_leave(self):
        self.put("idle", "5")
        p = self.start(TG_NOTIFY_MAX_WAIT="20")
        time.sleep(0.6)
        self.assertEqual(self.get("sent"), "")
        self.put("idle", "120")
        p.wait(10)
        self.assertIn("text=done", self.get("sent"))

    def test_input_in_the_terminal_cancels(self):
        self.put("idle", "0")
        p = self.start(TG_NOTIFY_MAX_WAIT="20")
        time.sleep(0.4)
        self.touch_tty(5)
        p.wait(10)
        self.put("idle", "999")
        self.assertEqual(self.get("sent"), "")

    def test_closed_terminal_cancels(self):
        self.run_bin("wait", str(self.dir / "gone"), "done")
        self.assertEqual(self.get("sent"), "")

    def test_gives_up_while_you_stay_at_the_mac(self):
        self.put("idle", "1")
        self.run_bin("wait", str(self.tty), "done")
        self.assertEqual(self.get("sent"), "")


class ClaudeHook(Case):
    def test_waiting_kinds_alert_with_project_name(self):
        for kind in ["idle_prompt", "permission_prompt", "elicitation_dialog"]:
            self.put("sent", "")
            self.hook(kind, TG_NOTIFY_AWAY_SECONDS="6")
            self.assertIn("Claude needs your permission (my-repo)", self.get("sent"))

    def test_other_kinds_are_ignored(self):
        self.hook("auth_success", TG_NOTIFY_AWAY_SECONDS="6")
        self.assertEqual(self.get("sent"), "")

    def test_waits_out_the_rest_of_the_two_minutes(self):
        self.hook("permission_prompt")  # 114 s left, gives up after 2 s here
        self.assertEqual(self.get("sent"), "")

    def test_without_a_terminal_only_idle_time_counts(self):
        self.hook("idle_prompt", TG_NOTIFY_AWAY_SECONDS="6", TG_NOTIFY_TTY="")
        self.assertIn("my-repo", self.get("sent"))


class ClaudeStop(Case):
    """VS Code sessions never get idle_prompt, so the Stop hook has to do the job there."""

    def setUp(self):
        super().setUp()
        self.env.update(CLAUDE_CODE_ENTRYPOINT="claude-vscode", TG_NOTIFY_TTY="", TG_NOTIFY_AWAY_SECONDS="1")
        self.add_entry("first")

    def add_entry(self, prompt=None):
        entry = {"type": "user", "promptId": prompt} if prompt else {"type": "cost-state"}
        with open(self.dir / "transcript", "a") as f:
            f.write(json.dumps(entry, separators=(",", ":")) + "\n")

    def payload(self, **extra):
        return json.dumps({"hook_event_name": "Stop", "cwd": "/x/my-repo", "last_assistant_message": "secret",
                           "transcript_path": str(self.dir / "transcript"), **extra})

    def start(self, **env):
        p = subprocess.Popen([str(BIN), "claude-hook"], stdin=subprocess.PIPE, text=True, env={**self.env, **env})
        p.stdin.write(self.payload()); p.stdin.close()
        return p

    def test_finished_in_vscode_alerts_without_the_reply_text(self):
        self.run_bin("claude-hook", stdin=self.payload())
        self.assertIn("Claude finished (my-repo)", self.get("sent"))
        self.assertNotIn("secret", self.get("sent"))

    def test_missing_transcript_still_alerts(self):
        self.run_bin("claude-hook", stdin=self.payload(transcript_path="/nope"))
        self.assertIn("Claude finished (my-repo)", self.get("sent"))

    def test_finished_in_a_terminal_is_left_to_idle_prompt(self):
        self.run_bin("claude-hook", stdin=self.payload(), CLAUDE_CODE_ENTRYPOINT="cli")
        self.assertEqual(self.get("sent"), "")

    def test_waits_until_you_have_been_away_long_enough(self):
        self.run_bin("claude-hook", stdin=self.payload(), TG_NOTIFY_AWAY_SECONDS="120")
        self.assertEqual(self.get("sent"), "")

    def test_new_prompt_in_the_session_cancels(self):
        self.put("idle", "0")
        p = self.start(TG_NOTIFY_MAX_WAIT="20")
        time.sleep(0.6)
        self.add_entry("second")
        time.sleep(0.6)
        self.put("idle", "999")
        p.wait(10)
        self.assertEqual(self.get("sent"), "")

    def test_other_transcript_writes_do_not_cancel(self):
        self.put("idle", "0")
        p = self.start(TG_NOTIFY_MAX_WAIT="20")
        time.sleep(0.6)
        self.add_entry()
        time.sleep(0.6)
        self.put("idle", "999")
        p.wait(10)
        self.assertIn("Claude finished", self.get("sent"))


class SessionCase(Case):
    """Drives the hook with a transcript while you are still at the Mac; leave() sends what is left."""

    def setUp(self):
        super().setUp()
        self.env.update(CLAUDE_CODE_ENTRYPOINT="claude-vscode", TG_NOTIFY_TTY="", TG_NOTIFY_AWAY_SECONDS="1",
                        TG_NOTIFY_MAX_WAIT="20")
        self.put("idle", "0")
        self.entry(type="user", promptId="first")

    def entry(self, **entry):
        with open(self.dir / "transcript", "a") as f:
            f.write(json.dumps(entry, separators=(",", ":")) + "\n")

    def tool_use(self, *ids):
        for i in ids:
            self.entry(type="assistant", message={"content": [{"type": "tool_use", "id": i}]})

    def event(self, session="s1", **payload):
        p = subprocess.Popen([str(BIN), "claude-hook"], stdin=subprocess.PIPE, text=True, env=self.env)
        self.addCleanup(p.wait, 30)
        p.stdin.write(json.dumps({"session_id": session, "cwd": "/x/my-repo",
                                  "transcript_path": str(self.dir / "transcript"), **payload}))
        p.stdin.close()
        time.sleep(0.8)
        return p

    def permission(self, **kw):
        return self.event(hook_event_name="Notification", notification_type="permission_prompt",
                          message="Claude needs your permission", **kw)

    def leave(self, *processes):
        time.sleep(0.8)
        self.put("idle", "999")
        for p in processes:
            p.wait(10)
        return [line for line in self.get("sent").splitlines() if line.startswith("text=")]


class OneAlertPerSession(SessionCase):
    """An alert is dropped once you answered it, or once the session has something newer to say."""

    def test_finish_replaces_an_older_permission_alert(self):
        a = self.permission()
        b = self.event(hook_event_name="Stop")
        self.assertEqual(self.leave(a, b), ["text=🤖 Claude finished (my-repo)"])

    def test_sessions_do_not_replace_each_other(self):
        a = self.permission(session="s1")
        b = self.event(session="s2", hook_event_name="Stop")
        self.assertEqual(len(self.leave(a, b)), 2)

    def test_events_that_never_alert_replace_nothing(self):
        a = self.permission()
        b = self.event(hook_event_name="Notification", notification_type="auth_success")
        self.assertEqual(len(self.leave(a, b)), 1)

    def test_approving_cancels_while_the_tool_still_runs(self):
        self.tool_use("t1")
        a = self.permission()
        self.entry(type="call-started", toolUseId="t1")
        self.assertEqual(self.leave(a), [])

    def test_denying_cancels(self):
        self.tool_use("t1")
        a = self.permission()
        self.entry(type="user", promptId="first", message={"content": [{"type": "tool_result", "tool_use_id": "t1"}]})
        self.assertEqual(self.leave(a), [])

    def test_another_tool_finishing_does_not_cancel(self):
        self.tool_use("t1", "t2")
        self.entry(type="call-started", toolUseId="t2")
        a = self.permission()
        self.entry(type="user", promptId="first", message={"content": [{"type": "tool_result", "tool_use_id": "t2"}]})
        self.assertEqual(len(self.leave(a)), 1)

    def test_unwritable_state_still_alerts(self):
        self.env["TG_NOTIFY_STATE"] = "/dev/null/nope"
        self.assertEqual(len(self.leave(self.permission())), 1)

    def test_state_is_cleaned_up(self):
        self.leave(self.permission())
        self.assertEqual(list((self.dir / "state").glob("*")), [])


class SessionTitle(SessionCase):
    """The title tells apart sessions of the same folder."""

    def sent_after(self, process):
        self.leave(process)
        return self.get("sent")

    def test_title_is_on_its_own_line(self):
        self.entry(type="ai-title", aiTitle="Fix login")
        self.assertIn("text=🤖 Claude finished (my-repo)\nFix login\n", self.sent_after(self.event(hook_event_name="Stop")))

    def test_permission_alerts_have_it_too(self):
        self.entry(type="ai-title", aiTitle="Fix login")
        self.assertIn("needs your permission (my-repo)\nFix login\n", self.sent_after(self.permission()))

    def test_newest_title_wins_also_when_written_during_the_wait(self):
        self.entry(type="ai-title", aiTitle="Old")
        p = self.event(hook_event_name="Stop")
        self.entry(type="ai-title", aiTitle="New")
        sent = self.sent_after(p)
        self.assertIn("(my-repo)\nNew\n", sent)
        self.assertNotIn("Old", sent)

    def test_your_own_title_beats_a_generated_one(self):
        self.entry(type="custom-title", customTitle="Mine")
        self.entry(type="ai-title", aiTitle="Generated")
        sent = self.sent_after(self.event(hook_event_name="Stop"))
        self.assertIn("(my-repo)\nMine\n", sent)
        self.assertNotIn("Generated", sent)
