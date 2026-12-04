from pathlib import Path
import plistlib
import stat
import tempfile
import unittest

from deploy.laptop.render_launchd import launch_agents, write_agents


class LaunchAgentTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.home = Path(self.temporary.name).resolve() / "Host User"
        self.project = self.home / "Aether Applied & Work"

    def test_service_commands_preserve_spaces_and_local_access(self):
        agents = launch_agents(self.project, self.home)
        web = agents["com.aetherapplied.brain.web"]
        self.assertEqual(web["ProgramArguments"][0], str(self.project / ".venv/bin/gunicorn"))
        self.assertIn("127.0.0.1:5050", web["ProgramArguments"])
        self.assertEqual(web["WorkingDirectory"], str(self.project))
        self.assertEqual(web["Umask"], 0o077)
        self.assertEqual(web["KeepAlive"], {"SuccessfulExit": False})
        self.assertTrue(web["RunAtLoad"])
        worker = agents["com.aetherapplied.brain.worker"]
        self.assertEqual(worker["ProgramArguments"], [str(self.project / ".venv/bin/python"), "-m", "company_brain.worker"])
        for agent in agents.values():
            self.assertEqual(set(agent["EnvironmentVariables"]), {"BRAIN_DATABASE", "PYTHONUNBUFFERED"})
            self.assertEqual(agent["EnvironmentVariables"]["BRAIN_DATABASE"], str(self.home / ".local/share/aether-brain/data/company-brain.sqlite3"))

    def test_backup_is_scheduled_without_restart_loop(self):
        backup = launch_agents(self.project, self.home)["com.aetherapplied.brain.backup"]
        self.assertFalse(backup["RunAtLoad"])
        self.assertNotIn("KeepAlive", backup)
        self.assertEqual(backup["StartCalendarInterval"], {"Hour": 3, "Minute": 0})
        self.assertEqual(backup["ProgramArguments"][-1], str(self.home / ".local/share/aether-brain/backups"))

    def test_rendered_xml_is_private_and_repeatable(self):
        paths = write_agents(self.project, self.home)
        self.assertEqual(len(paths), 3)
        for path in paths:
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            with path.open("rb") as source:
                self.assertEqual(plistlib.load(source)["Label"], path.stem)
        self.assertEqual(write_agents(self.project, self.home), paths)
        self.assertEqual(len(list(paths[0].parent.iterdir())), 3)

    def test_other_installation_is_not_overwritten(self):
        paths = write_agents(self.project, self.home)
        originals = [path.read_bytes() for path in paths]
        with self.assertRaises(ValueError):
            write_agents(self.home / "Different Project", self.home)
        self.assertEqual([path.read_bytes() for path in paths], originals)

    def test_symlink_is_not_replaced(self):
        directory = self.home / "Library/LaunchAgents"
        directory.mkdir(parents=True)
        target = self.home / "unrelated.plist"
        target.write_text("preserve")
        destination = directory / "com.aetherapplied.brain.web.plist"
        destination.symlink_to(target)
        with self.assertRaises(ValueError):
            write_agents(self.project, self.home)
        self.assertTrue(destination.is_symlink())
        self.assertEqual(target.read_text(), "preserve")
