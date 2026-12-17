import errno
import importlib.util
import socket
import unittest
from pathlib import Path
from unittest.mock import patch
spec = importlib.util.spec_from_file_location('netcat', Path(__file__).with_name('Test-NetCatnection.py'))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

class Tests(unittest.TestCase):

    def test_open_real(self):
        with socket.socket() as s:
            s.bind(('127.0.0.1', 0))
            s.listen()
            self.assertEqual(m.probe('127.0.0.1', s.getsockname()[1])[0], 'OPEN')

    def test_refused_real(self):
        with socket.socket() as s:
            s.bind(('127.0.0.1', 0))
            self.assertEqual(m.probe('127.0.0.1', s.getsockname()[1])[0], 'CLOSED')

    def test_timeout(self):
        with patch.object(m.socket, 'create_connection', side_effect=TimeoutError()):
            self.assertEqual(m.probe('127.0.0.1', 80)[0], 'TIMEOUT')

    def test_unreachable(self):
        with patch.object(m.socket, 'create_connection', side_effect=OSError(errno.ENETUNREACH, 'unreachable')):
            self.assertEqual(m.probe('127.0.0.1', 80)[0], 'UNREACHABLE')

    def test_error(self):
        with patch.object(m.socket, 'create_connection', side_effect=OSError(errno.EACCES, 'denied')):
            self.assertEqual(m.probe('127.0.0.1', 80)[0], 'ERROR')

    def test_retry_success(self):
        seq = [TimeoutError(), object()]

        class Dummy:

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        def side(*a, **k):
            x = seq.pop(0)
            if isinstance(x, Exception):
                raise x
            return Dummy()
        with patch.object(m.socket, 'create_connection', side_effect=side):
            self.assertEqual(m.probe_with_retry('127.0.0.1', 80)[0], 'OPEN')

    def test_retry_timeout(self):
        with patch.object(m.socket, 'create_connection', side_effect=TimeoutError()):
            status, _, detail, retried = m.probe_with_retry('127.0.0.1', 80)
            self.assertEqual(status, 'TIMEOUT')
            self.assertTrue(retried)
            self.assertIn('extended', detail)

    def test_fast_no_retry(self):
        with patch.object(m, 'probe', return_value=('TIMEOUT', 3000, 'No TCP response')) as probe:
            result = m.probe_with_retry('127.0.0.1', 80, *m.MODES['FAST'])
            self.assertEqual(result[0], 'TIMEOUT')
            self.assertFalse(result[3])
            probe.assert_called_once_with('127.0.0.1', 80, 3.0)

    def test_normal_retry(self):
        with patch.object(m, 'probe', side_effect=[('TIMEOUT', 3000, 'timeout'), ('OPEN', 110, 'connected')]) as probe:
            result = m.probe_with_retry('127.0.0.1', 80, *m.MODES['NORMAL'])
            self.assertEqual(result, ('OPEN', 3110, 'TCP connected on extended retry (6s)', True))
            self.assertEqual([c.args[2] for c in probe.call_args_list], [3.0, 6.0])

    def test_slow_retry(self):
        events = []
        with patch.object(m, 'probe', side_effect=[('TIMEOUT', 6000, 'timeout'), ('TIMEOUT', 15000, 'timeout')]) as probe:
            result = m.probe_with_retry('127.0.0.1', 80, *m.MODES['SLOW LINK'], on_retry=events.append)
            self.assertEqual(result[:2], ('TIMEOUT', 21000))
            self.assertEqual(events, [15.0])
            self.assertEqual([c.args[2] for c in probe.call_args_list], [6.0, 15.0])

    def test_no_retry_closed(self):
        with patch.object(m, 'probe', return_value=('CLOSED', 10, 'refused')) as probe:
            self.assertEqual(m.probe_with_retry('127.0.0.1', 80, *m.MODES['SLOW LINK'])[0], 'CLOSED')
            probe.assert_called_once()

    def test_only_four(self):
        self.assertEqual([p for p, _ in m.PORTS], [80, 8000, 443, 554])

    def test_optional_blank(self):
        self.assertEqual(m.selected_ports('  '), m.PORTS)

    def test_custom_port(self):
        self.assertEqual(m.selected_ports('81'), m.PORTS + ((81, 'CUSTOM'),))

    def test_valid_boundaries(self):
        self.assertEqual(m.parse_extra('1'), 1)
        self.assertEqual(m.parse_extra('65535'), 65535)

    def test_invalid_port(self):
        for value in ('0', '65536', '-1', 'abc', '1.5', '80', '8000', '443', '554'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                m.selected_ports(value)

    def test_layout(self):
        for count in (4, 5):
            layout = m.card_layout(count)
            self.assertEqual(len(layout), count)
            self.assertAlmostEqual(sum(layout[-1]), 1374)
            for a, b in zip(layout, layout[1:]):
                self.assertAlmostEqual(b[0] - sum(a), 13)

    def test_maximum_size(self):
        self.assertEqual(m.bounded_width(1920, 1080, 704 * 1.25), 880)
        self.assertEqual(m.bounded_width(1920, 1080, 2000), 1056)

    def test_disable_maximize_only(self):
        from unittest.mock import MagicMock
        u = MagicMock()
        style = 13565952
        u.GetWindowLongW.return_value = style
        m.App.disable_maximize(None, u, 123)
        u.SetWindowLongW.assert_called_once_with(123, -16, style & ~65536)
        u.SetWindowPos.assert_called_once_with(123, None, 0, 0, 0, 0, 55)

    def test_already_disabled(self):
        from unittest.mock import MagicMock
        u = MagicMock()
        u.GetWindowLongW.return_value = 13500416
        m.App.disable_maximize(None, u, 123)
        u.SetWindowLongW.assert_not_called()
        u.SetWindowPos.assert_not_called()
if __name__ == '__main__':
    unittest.main()
