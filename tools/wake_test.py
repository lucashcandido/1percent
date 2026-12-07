import json, subprocess, wave
from vosk import Model, KaldiRecognizer, SetLogLevel
SetLogLevel(-1)
m = Model("model")
G = ["kurt anna","korte anna","kort anna","kor tanne","hey kurt anna","hey korte anna","hey kort anna","[unk]"]
WAKE = lambda t: any(p in t for p in ["kurt anna","korte anna","kort anna","kor tanne"])
tests = {"Cortana":1,"Hey Cortana":1,"Cortana, zeig mir den Oktober":1,"Hallo Cortana":1,
  "Kurt hat heute Geburtstag":0,"Wie spät ist es":0,"Ich gehe morgen einkaufen":0,"Anna kommt später":0,"Kartoffeln und Tomaten":0,"Die Tanne im Garten":0}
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
