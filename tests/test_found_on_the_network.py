"""Sofa 1.5.52: TVs, Sofa Boxes and the Sofa apps keep finding Sofa on the home network (sofa/dlna.py, SSDP).

The case, on a household's iMac: one night its network went away for a moment while a Sofa app was searching. Working
out which of Sofa's addresses to answer from failed ("Network is unreachable"), that error ended the part of Sofa that
hears the searches, and for four days, until Sofa was restarted, the Roku channel, the Fire TV app and the boxes that
search this way didn't find it. The same iMac also moves between its cable and Wi-Fi, each with its own address, and
Sofa only listened on the networks it was on when it started.

Here the searches come from a stand-in socket, so nothing is sent on the real network."""
import errno
import socket
import time
import types
import unittest
from unittest import mock

import tests  # noqa: F401  (sets Sofa up for the tests)
from sofa import dlna

SEARCH = ("M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: \"ssdp:discover\"\r\nMX: 1\r\nST: %s\r\n\r\n"
          % dlna.SOFA_ST).encode()


class Done(BaseException):
    """Ends the stand-in listening (not an Exception, so nothing in Sofa catches it)."""


class Listening:
    """The socket Sofa listens on: hands over the searches it's given, one by one, and keeps what's sent back."""

    def __init__(self, searches=()):
        self.searches = list(searches)
        self.sent, self.joined, self.refuse = [], [], {}

    def setsockopt(self, level, opt, value):
        if opt == socket.IP_ADD_MEMBERSHIP:
            ip = socket.inet_ntoa(value[4:])
            if ip in self.refuse:
                raise OSError(self.refuse[ip], "stand-in")
            self.joined.append(ip)

    def bind(self, addr):
        pass

    def recvfrom(self, size):
        if not self.searches:
            raise Done()
        return self.searches.pop(0)

    def sendto(self, data, peer):
        self.sent.append((data.decode(), peer))

    def close(self):
        pass


class Asking:
    """The throwaway socket _local_ip_for uses to ask which of this computer's addresses faces a searcher."""
    unreachable = set()

    def __init__(self, *args):
        self.peer = None

    def connect(self, addr):
        if addr[0] in Asking.unreachable:
            raise OSError(errno.ENETUNREACH, "Network is unreachable")
        self.peer = addr[0]

    def getsockname(self):
        return ("10.0.0.24", 50000)

    def close(self):
        pass


def only_in_dlna(make):
    """The socket module as sofa/dlna.py sees it, with its sockets made by `make` (the rest of Sofa keeps the real ones)."""
    return mock.patch.object(dlna, "socket", types.SimpleNamespace(**dict(vars(socket), socket=make)))


class Searches(unittest.TestCase):
    def setUp(self):
        dlna._joined.clear()
        dlna._sock[0] = None
        self.addCleanup(dlna._sock.__setitem__, 0, None)
        Asking.unreachable = {"10.0.0.66"}

    def listen(self, sock, addresses=("10.0.0.24",)):
        def make(family=socket.AF_INET, kind=socket.SOCK_STREAM, proto=0):
            return sock if proto == socket.IPPROTO_UDP else Asking()
        with only_in_dlna(make), \
                mock.patch.object(dlna, "lan_addresses", return_value=list(addresses)):
            with self.assertRaises(Done):
                dlna._listener()

    def test_a_search_that_cant_be_answered_doesnt_end_the_listening(self):
        sock = Listening([(SEARCH, ("10.0.0.66", 50001)),     # the network went away: no address faces this one
                          (b"\xff\xfe not a search at all", ("10.0.0.7", 50002)),
                          (SEARCH, ("10.0.0.7", 50003))])      # ...and the next app that searches is answered
        self.listen(sock)
        self.assertEqual([peer for _text, peer in sock.sent], [("10.0.0.7", 50003)])
        self.assertIn("LOCATION: http://10.0.0.24:", sock.sent[0][0])
        self.assertIn("ST: %s" % dlna.SOFA_ST, sock.sent[0][0])

    def test_the_address_a_searcher_is_answered_from(self):
        with only_in_dlna(Asking):
            self.assertEqual(dlna._local_ip_for("10.0.0.7"), "10.0.0.24")
            self.assertIsNone(dlna._local_ip_for("10.0.0.66"))

    def test_listening_on_a_network_this_computer_joins_later(self):
        """From the cable to Wi-Fi: the new address is listened on within a minute (the announcer joins it)."""
        sock = Listening()
        self.listen(sock, addresses=["10.0.0.11"])
        self.assertEqual(sock.joined, ["10.0.0.11"])
        with mock.patch.object(dlna, "lan_addresses", return_value=["10.0.0.11", "10.0.0.24"]):
            dlna._join(sock)
        self.assertEqual(sock.joined, ["10.0.0.11", "10.0.0.24"])
        with mock.patch.object(dlna, "lan_addresses", return_value=["10.0.0.24"]):      # the cable out: .11 is gone
            dlna._join(sock)
        self.assertEqual(sock.joined, ["10.0.0.11", "10.0.0.24"])
        with mock.patch.object(dlna, "lan_addresses", return_value=["10.0.0.11", "10.0.0.24"]):   # and back
            dlna._join(sock)
        self.assertEqual(sock.joined, ["10.0.0.11", "10.0.0.24", "10.0.0.11"])

    def test_a_network_that_isnt_ready_is_asked_again(self):
        sock = Listening()
        sock.refuse = {"10.0.0.24": errno.EADDRNOTAVAIL}
        with mock.patch.object(dlna, "lan_addresses", return_value=["10.0.0.24"]):
            dlna._join(sock)
            self.assertEqual(sock.joined, [])
            sock.refuse = {}
            dlna._join(sock)
        self.assertEqual(sock.joined, ["10.0.0.24"])

    def test_already_listening_there_counts_as_joined(self):
        sock = Listening()
        sock.refuse = {"10.0.0.24": errno.EADDRINUSE}
        with mock.patch.object(dlna, "lan_addresses", return_value=["10.0.0.24"]):
            dlna._join(sock)
            sock.refuse = {}
            dlna._join(sock)
        self.assertEqual(sock.joined, [])                    # (not asked twice: it was in the group already)

    def test_a_computer_that_starts_before_its_network_is_up(self):
        sock = Listening()
        self.listen(sock, addresses=[])
        self.assertEqual(sock.joined, [])
        with mock.patch.object(dlna, "lan_addresses", return_value=["192.168.1.40"]):
            dlna._join(sock)
        self.assertEqual(sock.joined, ["192.168.1.40"])

    def test_the_announcer_keeps_joining_even_with_tv_sharing_off(self):
        """The Sofa apps' own search is answered with sharing off, so the joining can't depend on it."""
        sock, rounds = Listening(), []

        def sleep(seconds):
            rounds.append(seconds)
            if len(rounds) == 2:
                raise Done()
        dlna._sock[0] = sock
        try:
            with mock.patch.object(dlna.config, "get", return_value=False), \
                    mock.patch.object(dlna, "lan_addresses", return_value=["10.0.0.24"]), \
                    mock.patch.object(dlna, "notify") as told, \
                    mock.patch.object(dlna, "time", types.SimpleNamespace(sleep=sleep, time=time.time)):
                with self.assertRaises(Done):
                    dlna._announcer()
        finally:
            dlna._sock[0] = None
        self.assertEqual(sock.joined, ["10.0.0.24"])
        told.assert_not_called()


if __name__ == "__main__":
    unittest.main()
