# Codex Imagegen Prompts

Use Codex imagegen for visual backgrounds and conceptual stills. Do not ask the user for an image-generation API key.

Important: ask imagegen to avoid all text, letters, numbers, logos, watermarks, and UI labels. The Python script adds readable Chinese/English text afterward.

## Cover Background

Use this prompt and adapt the subject nouns only:

```text
Create a premium 16:9 YouTube finance explainer thumbnail background, no text, no letters, no numbers, no logos, no watermark. Subject: [TOPIC]. Visual language: high-end finance editorial, dark luxury retail and business environment, subtle contrast between old status consumption and pragmatic value consumption, cinematic lighting, sharp foreground detail, slightly darkened empty space on the left for large headline text, secondary empty space on the right for data cards, diagonal gold and teal energy accents, sophisticated but not busy, realistic photographic base with polished editorial color grading.
```

Recommended size: 1920x1080.

## Outro Background

```text
Create a premium 16:9 finance channel conclusion background, no text, no letters, no numbers, no logos, no watermark. Dark teal-black editorial grid, subtle gold light bloom, calm high-end financial analysis mood, clean empty central/right area for conclusion text cards, tasteful depth, modern business documentary style, not a marketing poster.
```

Recommended size: 1920x1080.

## Conceptual Value Panel

Use for segments where stock footage is weak or misleading:

```text
Create a 16:9 dark high-end finance infographic background, no text, no letters, no numbers, no logos, no watermark. Subject: [COMPANY_OR_CATEGORY_VALUE_SHIFT]. Visual metaphor: technology, certainty, value, and long-term experience. Dark teal grid, gold accent lines, clean empty zones for overlay cards, premium editorial look, suitable for a Chinese finance explainer video.
```

The script can draw the actual chart/card text on top.

## When To Use Imagegen

- Use it for cover backgrounds.
- Use it for outro backgrounds if the default generated grid is not enough.
- Use it for abstract value panels, diagrams, and concept shots.
- Do not use it for user logos; logos should be provided by the user and stored locally in the profile.
