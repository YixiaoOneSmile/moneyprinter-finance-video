---
name: moneyprinter-finance-video
description: Build branded 16:9 finance explainer videos with MoneyPrinterTurbo plus Codex imagegen cover backgrounds, fixed YouTube-style thumbnail layout, chapter progress bar, bilingual subtitles, logo overlay, BGM support, and conclusion outro. Use when a user gives a topic and wants a repeatable MoneyPrinterTurbo video workflow, channel profile setup, Pexels/Pixabay material search, or a polished finance-channel video matching this style.
---

# MoneyPrinter Finance Video

## Workflow

Use this skill to turn a topic into a horizontal finance explainer video with a reusable channel style.

1. Create or load the channel profile.
   - If missing, ask only for: channel name, language, and optional logo path.
   - Store it with `scripts/mpt_finance_video.py init-profile`.
   - Ask for a licensed BGM path only when the user wants music; do not commit BGM files.
2. Bootstrap MoneyPrinterTurbo.
   - Run `scripts/mpt_finance_video.py bootstrap --workspace <dir> --start-api`.
   - Tell the user to configure Pexels and/or Pixabay keys for stock footage. Use `configure-keys` when they provide keys, or direct them to MoneyPrinterTurbo WebUI settings.
3. Generate the production spec from the user's topic.
   - Read `references/production-method.md`.
   - Write a full voiceover script, 4-5 chapters, search terms, exact bilingual caption timings, cover copy, outro copy, and any visual override panels.
   - Supply `video_script` and `video_terms`; do not require an LLM key inside MoneyPrinterTurbo for these.
4. Generate images with Codex imagegen when visual assets are needed.
   - Read `references/imagegen-prompts.md`.
   - Use Codex's image generation tool, not external image-generation API keys.
   - Prefer imagegen for cover/outro backgrounds and special conceptual stills. Let the bundled script draw all Chinese/English text.
5. Submit the base video to MoneyPrinterTurbo.
   - Use `scripts/mpt_finance_video.py submit --spec <spec.json> --mpt-dir <dir>`.
   - Use `video_source=pexels` or `pixabay` when keys exist, or `local` with uploaded local materials.
6. Apply the channel packaging pass.
   - Run `scripts/mpt_finance_video.py postprocess --spec <spec.json> --input <mpt-final.mp4> --output <final.mp4>`.
   - This adds the fixed thumbnail-style opening, top chapter progress bar, right-top logo, large bilingual white subtitles, optional value panels, and conclusion outro.
7. Verify the artifact.
   - Run `ffprobe` for `1920x1080`, H.264 video, and AAC audio.
   - Extract frames around the cover, a middle visual override, the tail, and the outro.
   - Check: no separate "follow" chapter, no next-episode preview, no Chinese square glyphs, logo does not cover subtitles or key subject matter.

## Key Rules

- Default to `16:9` unless the user explicitly asks for another aspect ratio.
- Keep the first seconds as a YouTube-style hook: strong question, big judgment, 2-3 data anchors.
- Make the intro ask the audience a question, then introduce the channel.
- Keep the outro as a conclusion, not a standalone subscribe chapter.
- Do not ask users for image-generation keys. Codex imagegen is the image path.
- Do not commit user keys, logo files, BGM files, generated videos, or local profile JSON.
- If Pexels/Pixabay footage is requested, remind the user those keys belong in MoneyPrinterTurbo.

## Commands

```bash
python scripts/mpt_finance_video.py init-profile \
  --channel-name "Your Channel" \
  --language zh-CN \
  --logo /absolute/path/logo.png \
  --bgm /absolute/path/licensed-bgm.mp3

python scripts/mpt_finance_video.py bootstrap \
  --workspace ~/MoneyPrinterTurbo \
  --start-api

python scripts/mpt_finance_video.py configure-keys \
  --mpt-dir ~/MoneyPrinterTurbo \
  --pexels-key "$PEXELS_API_KEY" \
  --pixabay-key "$PIXABAY_API_KEY"

python scripts/mpt_finance_video.py spec-template \
  --topic "Chinese high-net-worth consumption is becoming more pragmatic" \
  --output project/spec.json

python scripts/mpt_finance_video.py submit \
  --mpt-dir ~/MoneyPrinterTurbo \
  --spec project/spec.json

python scripts/mpt_finance_video.py postprocess \
  --spec project/spec.json \
  --input /path/to/moneyprinter/final-1.mp4 \
  --output project/final.mp4
```

## Resources

- `scripts/mpt_finance_video.py`: profile, MoneyPrinterTurbo bootstrap, key configuration, spec template, API submission, and post-processing.
- `references/production-method.md`: reusable editorial and visual method.
- `references/imagegen-prompts.md`: fixed Codex imagegen prompts for cover/outro/background assets.
- `assets/`: generated style references and placeholder directories only; do not store private channel assets here.
