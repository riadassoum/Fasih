# 2.1: during say all, an index mark with no audio ready used to be sent with 1 ms of silence, cutting the wave (a click)
import sys,types,math,array,os
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
from unittest import mock
for m in ["nvwave","synthDriverHandler","speech","speech.commands","languageHandler","config","logHandler","globalVars","addonHandler","speechXml","synthDrivers","nvdaBuiltin","winUser","winKernel","NVDAHelper","gui","wx","core","queueHandler","globalPluginHandler","api","ui","braille","extensionPoints","driverHandler","autoSettingsUtils","autoSettingsUtils.driverSetting","autoSettingsUtils.utils"]:
    sys.modules[m]=mock.MagicMock()
sys.path.insert(0,os.path.join(ROOT,"addon_src","synthDrivers"))
src=open(os.path.join(ROOT,"addon_src","synthDrivers","fasih","__init__.py")).read()
a=src.index("class AudioPlayer:"); b=src.index("class MarkCallback:")
sys.path.insert(0,os.path.join(ROOT,"addon_src"))
import loudness, threading
feeds=[]; notes=[]
class P:
    def feed(self,data,onDone=None): feeds.append(data); (onDone and onDone())
    def stop(self): pass
    def idle(self): pass
ns={"_quick_turns":mock.MagicMock(),"threading":threading,"array":array,"log":mock.MagicMock(),"nvwave":mock.MagicMock(),"synthIndexReached":types.SimpleNamespace(notify=lambda synth,index: notes.append(index)),
    "_post_filter":loudness.Output(6.0)}
exec(src[a:b],ns)
ap=ns["AudioPlayer"](mock.MagicMock(),threading.Event()); ap.get_player=lambda: P(); ap._AudioPlayer__sample_rate=24000
sig=array.array("h",[int(8000*math.sin(2*math.pi*150*n/24000)) for n in range(24000)])
ap.on_new_message()
pos=0; k=0
for size in [300,20,500,10,10,700,30,2000,5,400]:
    ap.play(sig[pos:pos+size].tobytes()); pos+=size
    ap.on_index(k); k+=1
    ap.on_index(k); k+=1        # two marks in a row: the second used to add 1 ms of silence
ap.on_done()
ap.idle()                   # as the driver does before done: the sound queued ahead reaches the player
out=array.array("h"); [out.frombytes(f) for f in feeds]
zeros=max((len(r) for r in "".join("0" if v==0 else "1" for v in out[100:-100]).split("1")),default=0)
assert notes==list(range(k)), "marks lost"
assert zeros==0, "silence inserted inside speech: %d samples" % zeros
print("ok   say all: index marks never cut the wave")

# 2.22: sound for the speakers is not kept back: a premium voice makes its next block only once it has chosen the next
# stretch of the sentence, and the block before used to wait for it, so the voice said a syllable or two and stopped
del feeds[:]; del notes[:]
ap.on_new_message()
b1=sig[:3000].tobytes(); b2=sig[3000:6000].tobytes()
ap.play(b1); ap.play(b2)
ap._drain()
fed=sum(len(f) for f in feeds)
assert fed>=len(b1)+len(b2)-2*200, "the second block waited for a third: %d of %d bytes played" % (fed,len(b1)+len(b2))
ap.on_done(); ap.idle()
print("ok   the sound of a message is played as it comes, not one block behind")

# a mark goes with the last block still waiting in the queue, and is reported once that block has been played
gate=threading.Event(); order=[]
class Slow:
    def feed(self,data,onDone=None):
        gate.wait(5); order.append(("feed",len(data))); (onDone and onDone())
    def stop(self): pass
    def idle(self): pass
slow=Slow(); ap.get_player=lambda: slow
ns["synthIndexReached"].notify=lambda synth,index: order.append(("mark",index))
ap.on_new_message()
ap.play(sig[:3000].tobytes())          # given to the player, which is busy with it
import time
time.sleep(0.1)
ap.play(sig[3000:6000].tobytes())      # waits in the queue
ap.on_index(7)
gate.set(); ap._drain()
assert [o for o in order if o[0]=="mark"]==[("mark",7)], order
mi=order.index(("mark",7))
assert mi>=2 and order[mi-1][0]=="feed" and order[mi-1][1]>=5000, "the mark came before the sound it follows: %s" % order
ap.on_done(); ap.idle()
print("ok   an index mark is reported after the sound before it")
