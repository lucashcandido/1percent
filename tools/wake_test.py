import json, subprocess, wave
from vosk import Model, KaldiRecognizer, SetLogLevel
SetLogLevel(-1)
m = Model("model")
WAKEP=["kort anna","kurt anna","korte anna","hey kort anna","hey kurt anna","hey korte anna"]
DEC=open("tools/wake_decoys.txt").read().split()
G = WAKEP+DEC+["[unk]"]
import re
WAKE = lambda t: bool(re.search(r"(^| )(hey |hallo )?(kort|kurt|korte) anna( |$)", t))
tests = {"Cortana":1,"Hey Cortana":1,"Cortana, zeig mir den Oktober":1,"Hallo Cortana":1,
  "Kurt hat heute Geburtstag":0,"Wie spät ist es":0,"Ich gehe morgen einkaufen":0,"Anna kommt später":0,"Kartoffeln und Tomaten":0,"Die Tanne im Garten":0,"Kurz vor acht":0,"Ich habe Hunger":0,"Morgen kommt meine Tante":0,"Kannst du das machen":0,"Was kostet das":0,"Konto und Karte":0,"Die Torte ist lecker":0,"Hast du Anna gesehen":0,"Ich trinke einen Kaffee":0,"Zeig mir den Oktober":0}
voices=["de","de+m3","de+f2","de+f4"]
ok=0;n=0
for v in voices:
  for s,exp in tests.items():
    subprocess.run(["espeak-ng","-v",v,"-s","150","-w","/tmp/a.wav",s],check=True)
    subprocess.run(["ffmpeg","-loglevel","quiet","-y","-i","/tmp/a.wav","-ar","16000","-ac","1","/tmp/b.wav"],check=True)
    wf=wave.open("/tmp/b.wav","rb");r=KaldiRecognizer(m,16000,json.dumps(G));r.SetWords(True)
    while True:
      d=wf.readframes(4000)
      if not d:break
      r.AcceptWaveform(d)
    res=json.loads(r.FinalResult());t=res.get("text","");confs=[w.get("conf") for w in res.get("result",[])]
    got=1 if WAKE(t) else 0;n+=1;ok+=got==exp
    print(f"{'OK ' if got==exp else 'XX '} {v:6} {s:35} -> {t!r} {confs}")
print(f"{ok}/{n} richtig")
