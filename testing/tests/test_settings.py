from display_usage import monitor
from display_usage.monitor import SETTING_NAMES, SETTING_PREFIXES
from testing.fakes.project import PROJECT_SETTINGS


class TestProjectSettings:
    def test_monitor_reads_the_project_settings(self):
        assert monitor.settings is PROJECT_SETTINGS

    def test_wifi_must_be_set_by_the_user(self):
        assert (PROJECT_SETTINGS.WIFI_SSID, PROJECT_SETTINGS.WIFI_PASSWORD) == ("", "")

    def test_display_settings_keep_the_board_defaults(self):
        display_settings = [
            getattr(PROJECT_SETTINGS, name)
            for name in dir(PROJECT_SETTINGS)
            if name.startswith("DISPLAY_")
        ]

        assert display_settings
        assert set(display_settings) == {None}

    def test_setting_names_list_every_prefixed_setting(self):
        prefixed = [
            name
            for name in dir(PROJECT_SETTINGS)
            if any(name.startswith(prefix) for prefix in SETTING_PREFIXES)
        ]

        assert sorted(SETTING_NAMES) == sorted(prefixed)
