import os

os.environ["PYTORCH_ENABLE_MPS_FALLBACK"] = "1"

import soundfile as sf
import torch
from qwen_tts import Qwen3TTSModel

MODEL_ID = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"

model = Qwen3TTSModel.from_pretrained(
    MODEL_ID,
    device_map="mps",
    dtype=torch.float16,
)

wavs, sr = model.generate_voice_design(
    text="Здравствуйте. Сегодня мы попробуем спокойно разобраться в теме, вокруг которой обычно слишком много громких заявлений и слишком мало ясных объяснений.",
    language="Russian",
    instruct="Мужчина около тридцати пяти лет. Тёплый баритональный голос средней глубины, омфортный для длительного прослушивания. Чистый студийный голос без слышного дыхания, без придыханий, без пауз перед первой фразой, спокойная уверенная подача. Речь естественная, разговорная, без театральности. Темп средний.",
)

sf.write("test_voice02.wav", wavs[0], sr)
print("saved: test_voice02.wav")
