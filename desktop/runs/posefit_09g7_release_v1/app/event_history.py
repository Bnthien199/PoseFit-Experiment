"""Bound lifecycle metadata in RAM while preserving the existing list interface."""
class EventHistory(list):
    def __init__(self,capacity=2048):
        if type(capacity) is not int or capacity<=0:raise ValueError('Event history capacity must be a positive integer')
        super().__init__();self.capacity=capacity;self.evicted=0
    def append(self,item):
        super().append(item)
        overflow=len(self)-self.capacity
        if overflow>0:super().__delitem__(slice(0,overflow));self.evicted+=overflow
    def extend(self,items):
        for item in items:self.append(item)
    def __iadd__(self,items):self.extend(items);return self
