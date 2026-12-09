"""One source-seconds→packet-us boundary; retain original seconds for legacy arithmetic."""
import math,numbers
CLOCK_CONTRACT='PACKET_US_V2'
class PacketTime(float):
    def __new__(cls,seconds):
        if isinstance(seconds,cls):return seconds
        if isinstance(seconds,bool) or not isinstance(seconds,numbers.Real):raise TypeError('Packet source timestamp must be numeric seconds')
        value=float(seconds)
        if not math.isfinite(value) or not 0<=value<(2**63-2)/1_000_000:raise ValueError('Packet timestamp outside finite nonnegative int64-us range')
        obj=float.__new__(cls,value);object.__setattr__(obj,'_packet_us',round(value*1_000_000));return obj
    @property
    def packet_us(self):return self._packet_us
    def __setattr__(self,name,value):raise AttributeError('Packet time is immutable')
    def __reduce__(self):return (_restore_packet,(float(self),self._packet_us))
def _restore_packet(seconds,microseconds):
    # Owned-process serialization preserves the already normalized endpoint.
    obj=float.__new__(PacketTime,seconds);object.__setattr__(obj,'_packet_us',microseconds);return obj
def packet_time(seconds):return seconds if isinstance(seconds,PacketTime) else PacketTime(seconds)
def packet_us(seconds):return packet_time(seconds).packet_us
