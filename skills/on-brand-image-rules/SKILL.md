---
name: on-brand-image-rules
description: Set a brand's lasting image rules (light, lens and framing, composition, colour and tone, material, mood, never), and write an on-brand image or video prompt for whichever model the user names, built from those rules at the moment they ask. Use when the user wants an image prompt, photo or illustration direction, art direction or a shot list that follows their brand, or wants to set or change the brand's image or photography rules. Not for colours, fonts and layout (on-brand-builder), written voice (on-brand-voice) or checking finished files (on-brand-check).
---

# Image Rules

Two jobs: keep a brand's image rules, and write prompts from them.
The rules are the ones photographers and artists have always used, so they hold whatever model comes next. Prompts are written fresh for the model named, each time. Never store per-model prompt notes in the brand.

`OB` = `<this skill's folder>/../../scripts/on_brand.py`. Run it as `python3 OB ...` (Windows: `py -3 OB ...`).

## Which brand

Use the brand they name. If they don't, run `python3 OB list`: one brand, use it; several, ask which. Read `<brands folder>/<brand>/rules.md` (folder from `python3 OB home`) and tokens.json before anything else.

## Setting the rules

Interview **one question per message**, each with your recommended answer and why. Ground every recommendation in craft, not taste words:
- **Light:** source, direction, hard or soft, colour temperature, time of day, how shadows fall.
- **Lens and framing:** focal length feel (wide, normal, long), distance, camera height and angle, depth of field.
- **Composition:** where the subject sits, negative space, horizon, symmetry or not, what leads the eye.
- **Colour and tone:** the brand palette in images, contrast, grade, black and white or not. Must agree with tokens.json.
- **Material and texture:** surfaces, grain, finish, sharpness.
- **Mood:** two or three words, and what an image must never feel like.
- **Never:** what is always off-brand in an image.

Write them under `## Image` in rules.md as plain rules, add a Sources line with the date, and run `python3 OB validate <brand>`.

## Writing a prompt

1. Ask what the image is for and **which model** it's for, if they didn't say. Don't assume a model.
2. Study what that model responds to now: its official prompting guide if your web tools can reach it, otherwise say you're working from general knowledge of that model. Models change, so never rely on a stored note.
3. Translate the brand's image rules into that model's terms: its preferred order, length, parameters and style of description. Keep every rule; drop none to fit a template.
4. Give the prompt in its own code block, then a short list of which brand rule each part carries, so they can see nothing was lost.
5. If the request breaks a brand rule (for example a colour outside the palette), say which rule and ask before writing it anyway.

## Reviewing images

Code can't measure light, composition or mood. Read `<this skill's folder>/../../gates.json`. Only if `image_ai_review` is `true`, offer an AI review of an image against the Image rules, and label it as AI judgement, not a measurement. If it is `false`, say plainly that reviewing images against the brand isn't switched on in this version, and offer the rule list so they can compare by eye.
