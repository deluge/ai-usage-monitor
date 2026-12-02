import pytest

from display_usage.errors import WifiError
from display_usage.wifi import CLOCK_SYNC_INTERVAL, Wifi


class TestInit:
    def test_activates_the_station_interface(self, wifi, micropython_network):
        assert (wifi.ssid, wifi.password) == ("Home", "secret")
        assert micropython_network.hostnames == ["usage-monitor"]
        assert wifi.wlan.interface == micropython_network.STA_IF
        assert wifi.wlan.is_active is True
        assert wifi.wlan.settings == {}

    def test_options_set_hostname_and_tx_power(self, tuned_wifi, micropython_network):
        assert micropython_network.hostnames == ["claude"]
        assert tuned_wifi.wlan.settings == {"txpower": 8.5}

    def test_delays_default_and_can_be_changed(self, wifi, micropython_network):
        tuned = Wifi("Home", "secret", error_retry_delay=60, wait_delay=2)

        assert (wifi.error_retry_delay, wifi.wait_delay) == (15, 1)
        assert (tuned.error_retry_delay, tuned.wait_delay) == (60, 2)


class TestConnect:
    def test_idle_starts_connecting(self, wifi):
        assert wifi.connect() is False
        assert wifi.wlan.connect_calls == [("Home", "secret")]

    def test_connecting_waits(self, wifi, micropython_network):
        wifi.wlan.state = micropython_network.STAT_CONNECTING

        assert wifi.connect() is False
        assert wifi.wlan.connect_calls == []

    def test_busy_driver_is_logged(self, wifi, capsys):
        wifi.wlan.connect_error = OSError("Wifi Internal Error")

        assert wifi.connect() is False
        assert "Wi-Fi: Wifi Internal Error" in capsys.readouterr().err

    @pytest.mark.parametrize(
        "status, message",
        [("STAT_WRONG_PASSWORD", "Wrong password"), ("STAT_NO_AP_FOUND", "Not found")],
    )
    def test_known_errors_raise_after_retrying(
        self, wifi, micropython_network, status, message
    ):
        wifi.wlan.state = getattr(micropython_network, status)

        with pytest.raises(WifiError) as error:
            wifi.connect()

        assert str(error.value) == message
        assert wifi.wlan.connect_calls == [("Home", "secret")]

    def test_connected_syncs_clock(self, wifi, micropython_clock):
        wifi.wlan.connected = True

        assert wifi.connect() is True
        assert micropython_clock.synced == 1
        assert wifi.wlan.connect_calls == []


class TestSyncClock:
    def test_syncs_again_after_interval(self, wifi, micropython_clock):
        wifi.wlan.connected = True
        micropython_clock.ms = 5000
        wifi.connect()

        micropython_clock.ms += CLOCK_SYNC_INTERVAL - 1
        wifi.connect()
        assert micropython_clock.synced == 1

        micropython_clock.ms += 1
        wifi.connect()
        assert micropython_clock.synced == 2
