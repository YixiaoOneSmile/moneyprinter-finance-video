# Production Method

## Editorial Structure

Use this pattern for finance explainers:

1. Cover hook: one sharp question and one contrarian judgment.
2. Anchor question: ask the audience what changed.
3. Channel line: "Welcome to <channel name>" in the selected language.
4. Body: 4-5 chapters that move from evidence to interpretation.
5. Migration case: one concrete company/product/category example.
6. Conclusion: reframe the apparent downturn as a behavioral shift.
7. CTA: embed follow/subscribe naturally inside the conclusion.

For Chinese finance videos, a strong structure is:

- `前言`
- `高奢降温`
- `预期重算`
- `汽车迁移`
- `消费觉醒`

Never make `关注`, `Subscribe`, or `下一期` a top progress-bar chapter unless the user explicitly asks for a marketing end screen.

## Cover Layout

The cover is not a plain title card. It should look like a premium YouTube thumbnail:

- Big question, 6-10 Chinese characters if possible.
- One red emphasis phrase.
- One turquoise judgment bar.
- Three small data/value anchors on the right or bottom.
- Darkened luxury/finance background with gold and teal accents.
- Channel logo may sit top-right if supplied, but text must not depend on the logo.

Imagegen should create only the background. The script draws Chinese text, numbers, and cards to avoid garbled text.

## Captions

Use exact caption events from the final script:

- Chinese line above, English line below.
- White text, black stroke, no black rectangle background.
- Avoid trailing periods unless they carry meaning.
- Keep each caption short enough for one or two lines.

## Chapter Timing

Use natural chapter boundaries from the script. If exact audio timing is unknown before the first render, estimate timings and adjust after checking the generated audio/video.

The postprocess script accepts chapter objects:

```json
{"title": "高奢降温", "start": 17.0, "end": 47.0}
```

## Outro Layout

The outro is a conclusion page:

- Headline: "结论不是消费降级"
- Main line: "而是消费觉醒"
- Supporting line: one sentence summarizing the shift.
- Three conclusion cards, such as:
  - "不再买面子"
  - "更看确定性"
  - "价值能复利"
- CTA button: "认同这个判断，欢迎关注"

Do not preview the next episode by default.

## Verification

Before reporting completion:

1. Run `ffprobe` and confirm `1920x1080`, video stream, audio stream, and expected duration.
2. Confirm the local HTTP URL returns 200 if MoneyPrinterTurbo is serving the file.
3. Extract frames from:
   - Cover/opening.
   - One middle data or value panel.
   - Tail before outro.
   - Outro.
4. Inspect for:
   - No Chinese square glyphs.
   - No unwanted next-episode text.
   - No standalone follow chapter.
   - Logo does not block key content.
   - Captions match the voiceover.
