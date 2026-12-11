"""Transport which emulates a ZVT terminal without external I/O."""

from collections import deque
from urllib.parse import parse_qs, urlsplit

from ecrterm.common import Transport
from ecrterm.packets.base_packets import (
    Authorisation, Completion, EndOfDay, IntermediateStatusInformation,
    Packet, PacketReceived, PartialCancellation, PreAuthorisation, PrintLine,
    ReservationBooking, Reversal, StatusInformation)


class FakeTransport(Transport):
    """Return syntactically valid terminal responses for every command."""

    insert_delays = False

    def __init__(self, uri='fake://terminal'):
        parsed = urlsplit(uri)
        if parsed.scheme != 'fake':
            raise ValueError('Fake transport URI must start with fake://.')

        options = parse_qs(parsed.query)
        self.tid = options.get('tid', ['12345678'])[0]
        self.receipt = options.get('receipt', ['0001'])[0]
        self.version = options.get('version', ['PY3-ECRTERM-FAKE-1.0'])[0]
        self.amount = int(options.get('amount', ['0'])[0])
        self.terminal_status = int(options.get('status', ['0'])[0], 0)

        if len(self.tid) != 8 or not self.tid.isdigit():
            raise ValueError('Fake transport tid must contain 8 digits.')
        if len(self.receipt) != 4 or not self.receipt.isdigit():
            raise ValueError('Fake transport receipt must contain 4 digits.')
        if self.amount < 0:
            raise ValueError('Fake transport amount must not be negative.')
        if self.amount > 999999999999:
            raise ValueError('Fake transport amount is too large.')
        if self.terminal_status < 0 or self.terminal_status > 255:
            raise ValueError('Fake transport status must be a byte.')

        self.connected = False
        self.abort_receive = False
        self.sent_packets = []
        self._responses = deque()

    def connect(self, timeout=None):
        self.connected = True
        return True

    def close(self):
        self.connected = False

    def reset(self):
        self._responses.clear()
        self.abort_receive = False

    def _completion(self):
        return Completion(
            sw_version=self.version,
            terminal_status=self.terminal_status,
            status_byte=self.terminal_status,
            tid=self.tid,
            currency_code=978,
        )

    def _status_information(self, amount=None):
        return StatusInformation(
            amount=self.amount if amount is None else amount,
            receipt=self.receipt,
            result_code=0,
            card_type=0,
            time='120000',
            date_day='0101',
        )

    def _end_of_day_status_information(self):
        turnover = bytes.fromhex('{:012d}'.format(self.amount))
        number = 0 if self.amount == 0 else 1
        card_totals = bytes([number]) + turnover
        first_receipt = min(1, int(self.receipt))
        totals = (
            bytes.fromhex('{:04d}'.format(first_receipt)) +
            bytes.fromhex(self.receipt) +
            card_totals +
            (bytes(7) * 6)
        )
        packet = self._status_information()
        packet.totals = totals
        return packet

    def _responses_for(self, packet):
        if isinstance(packet, EndOfDay):
            return [
                self._end_of_day_status_information(),
                PrintLine(attribute=0, text='FAKE TERMINAL END OF DAY'),
                PrintLine(attribute=0, text='TOTAL EUR %.2f' % (
                    self.amount / 100.0)),
                self._completion(),
            ]
        if isinstance(packet, (
                Authorisation, PreAuthorisation, PartialCancellation,
                ReservationBooking, Reversal)):
            amount = packet.as_dict().get('amount', self.amount)
            return [
                IntermediateStatusInformation(intermediate_status=0x17),
                self._status_information(amount),
                self._completion(),
            ]
        return [self._completion()]

    def send(self, data: bytes, tries=0, no_wait=False):
        try:
            packet = Packet.parse(data)
        except NotImplementedError:
            packet = None
        self.sent_packets.append(packet if packet is not None else data)
        if no_wait:
            return True

        self._responses.clear()
        if packet is None or packet.wait_for_completion:
            self._responses.extend(self._responses_for(packet))
        return True, PacketReceived().serialize()

    def receive(self, timeout=None, *args, **kwargs):
        response = (
            self._responses.popleft() if self._responses
            else self._completion()
        )
        return True, response.serialize()
