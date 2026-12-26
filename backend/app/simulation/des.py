"""Small deterministic discrete event scheduler for offline installations."""
import heapq
import itertools

class Event:
    def __init__(self, env):
        self.env=env
        self.callbacks=[]
        self.triggered=False
        self.value=None
    def succeed(self,value=None):
        if self.triggered: return self
        self.triggered=True
        self.value=value
        callbacks,self.callbacks=self.callbacks,[]
        for callback in callbacks: self.env.schedule(0,lambda c=callback:c(self))
        return self
    def listen(self,callback):
        if self.triggered: self.env.schedule(0,lambda:callback(self))
        else: self.callbacks.append(callback)
    def __or__(self,other):
        result=Event(self.env)
        def done(event):
            if not result.triggered: result.succeed({event:event.value})
        self.listen(done); other.listen(done)
        return result

class Environment:
    def __init__(self):
        self.now=0.
        self.heap=[]
        self.seq=itertools.count()
    def schedule(self,delay,callback):
        heapq.heappush(self.heap,(self.now+delay,next(self.seq),callback))
    def timeout(self,delay):
        if delay<0: raise ValueError("Negative delay")
        e=Event(self)
        self.schedule(delay,e.succeed)
        return e
    def process(self,generator):
        e=Event(self)
        def resume(_=None):
            try:
                yielded=generator.send(None if _ is None else _.value)
                yielded.listen(resume)
            except StopIteration as stop: e.succeed(stop.value)
        self.schedule(0,resume)
        return e
    def run(self,until):
        if until <= self.now: raise ValueError("Time must advance")
        while self.heap and self.heap[0][0]<until:
            self.now,_,callback=heapq.heappop(self.heap)
            callback()
        self.now=until

class Request(Event):
    def __init__(self,resource):
        super().__init__(resource.env)
        self.resource=resource
        self.cancelled=False
        resource.queue.append(self)
        resource._trigger_put(None)
    def __enter__(self): return self
    def __exit__(self,*args):
        self.cancelled=True
        if self in self.resource.users: self.resource.users.remove(self)
        if self in self.resource.queue: self.resource.queue.remove(self)
        self.resource._trigger_put(None)

class Resource:
    def __init__(self,env,capacity):
        self.env=env
        self._capacity=capacity
        self.users=[]
        self.queue=[]
    @property
    def capacity(self): return self._capacity
    def request(self): return Request(self)
    def _trigger_put(self,_):
        while self.queue and len(self.users)<self.capacity:
            request=self.queue.pop(0)
            if not request.cancelled:
                self.users.append(request)
                request.succeed()
