# Voice Video Factory

Clone giọng bằng **VoiceStudio** → sinh audio → render MP4 bằng **HyperFrames**, tất cả trên GitHub Actions.

Repo: https://github.com/vanthuonghi/voice-video-factory

## ⚠️ Quy tắc giọng nói
Chỉ clone giọng khi có **sự đồng ý của chủ nhân giọng nói**. Mặc định repo dùng `assets/demo_voice.wav` (giọng mẫu đi kèm VoiceStudio) để test. Để dùng giọng của bạn:
1. Thay `assets/demo_voice.wav` bằng file WAV sạch của bạn (10–30 giây, nói rõ, không nhạc nền).
2. Sửa `assets/ref_text.txt` thành đúng câu bạn nói trong file WAV.
3. Sửa `script.txt` thành nội dung bạn muốn nói.
4. Vào Actions → **Render Voice Video** → Run workflow.

## Luồng chạy
```
VoiceStudio Docker (CPU, model k2-fsa/OmniVoice ~2.4GB, cache lại giữa các lần)
  → POST /models/install → POST /profiles (clone) → POST /v1/audio/speech
  → video/assets/voiceover.wav
HyperFrames → video/index.html (dọc 1080×1920) → output/video.mp4
  → release "moi-nhat": https://github.com/vanthuonghi/voice-video-factory/releases/download/moi-nhat/video.mp4
```

## Chi phí
- GitHub Actions: miễn phí với repo public (limit ~2000 phút/tháng).
- Model VoiceStudio: tải **2.4 GB** lần đầu, sau đó cache lại (không tải lại mỗi lần).
- Không cần ElevenLabs / FAL / API trả phí.

## Lưu ý pháp lý
VoiceStudio dùng giấy phép **AGPL-3.0**; model mặc định OmniVoice là **CC-BY-NC (phi thương mại)**. Kiểm tra giấy phép model trước khi dùng cho khách hàng trả phí.
