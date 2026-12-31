# Pinyin Sans

![The syllables mā, má, mǎ and mà set in Pinyin Sans, with the tone marks in white](documentation/images/hero.png)

Pinyin Sans is a typeface for [Hanyu Pinyin](https://en.wikipedia.org/wiki/Pinyin), the romanization of Mandarin Chinese. It is [IBM Plex Sans](https://github.com/IBM/plex) with the four tone marks redrawn so that they are easy to tell apart, even at small sizes.

It comes in 8 weights, each with an italic, as TTF and WOFF2. It is free to use under the [SIL Open Font License](OFL.txt).

**[Get the fonts](fonts)** · [Install](#install) · [When to use it](#when-to-use-it) · [License](#license)

## Why this font exists

In pinyin, the mark above the vowel is not decoration. It is the tone, and the tone decides which word you are reading.

![The four tones of ma, each with its pitch contour: first tone high and level, second rising, third dipping, fourth falling](documentation/images/tones.png)

Most typefaces draw these marks as European accents: small, steep wedges that stay out of the way of the letter. That suits a language where the reader already knows the word. It suits pinyin less well, because a learner reads the tone from the mark, and pinyin is often set very small above Chinese characters. At that size, a steep wedge pointing left looks a lot like one pointing right.

Pinyin Sans gives the marks the clarity of the letters.

![The letter a with each tone mark, in IBM Plex Sans above and Pinyin Sans below](documentation/images/compare.png)

## What is different from IBM Plex Sans

| | IBM Plex Sans | Pinyin Sans |
|---|---|---|
| Stroke | tapered (second and fourth tone) | the same thickness from end to end |
| Angle of the second and fourth tone | about 59° in Regular | 45° |
| First and third tone | wide | narrower, so they stay above their own letter |
| Second and fourth tone on *i*, *a*, *e*, *o* | | second a little to the right, fourth a little to the left |
| *a* and *g* | double-storey (the italic *a* is single-storey) | single-storey, as in schoolbooks |
| Circumflex of *ê* | steep | blunt and close to the letter, with room for a tone mark on top |
| Dots on i and j | | slightly lower in the lighter weights |

Everything else is IBM Plex Sans: the other letters, the spacing and the line height. The character set is the same too, plus *ǹ*, *ḿ* and their capitals. Only *a* and *g* have a different width, so text can reflow a little when you swap one font for the other.

## In use

![The opening lines of the Dào dé jīng by Lǎozǐ, with pinyin in Pinyin Sans above each Chinese character](documentation/images/poem.png)

Running text, in Regular. This is the old tale of the man at the border who loses his horse:

![Five paragraphs of pinyin, telling the folk tale Sài wēng shī mǎ](documentation/images/text.png)

Pinyin Sans has no Chinese characters. Pair it with a Chinese typeface; the characters shown here are Noto Sans CJK.

## When to use it

**Use Pinyin Sans for pinyin, and another font for everything else.**

The reason is that pinyin borrows its tone marks from European accents, and a computer does not know the difference. The `é` in the pinyin *xué* and the `é` in the French *café* are the same Unicode character, so a font has only one drawing for both. In Pinyin Sans, that drawing is the tone mark. Set French in it and every accent turns into a tone:

![A French sentence in IBM Plex Sans and in Pinyin Sans, where the accented letters show pinyin tone marks](documentation/images/french.png)

The text is still readable, but the accents look too heavy and too flat. They also stop matching their neighbours, because accents that pinyin does not use (`ç`, `ñ`, `î`, `ô`) keep their original IBM Plex drawing.

| Good for | Use another font for |
|---|---|
| Pinyin above or beside Chinese characters | French, Italian, Spanish, Portuguese, Catalan |
| Textbooks, flashcards, dictionaries, subtitles | Czech, Slovak, Polish, Croatian, Slovenian, Hungarian |
| Language-learning apps and websites | Latvian, Lithuanian, Irish, Icelandic, Vietnamese |
| Pinyin with English around it | any other text that uses `´` `` ` `` `ˇ` or `¯` as ordinary accents |

English, German, Dutch and Swedish hardly use these four marks, so apart from the *a* and *g* they look nearly the same as in IBM Plex Sans.

For a document that mixes pinyin with one of the languages on the right, **IBM Plex Sans is the natural partner**. Apart from *a* and *g* the letters are the same, so the two sit together well on a line.

### Mixing fonts on a web page

Mark up your pinyin with its language, and let CSS choose the font:

```html
<p lang="fr">Le mot <span lang="zh-Latn-pinyin">xuéxí</span> signifie « étudier ».</p>
```

```css
body           { font-family: "IBM Plex Sans", sans-serif; }
:lang(zh-Latn) { font-family: "Pinyin Sans", "IBM Plex Sans", sans-serif; }
```

In a word processor or layout program, make a character style for pinyin and set only that style in Pinyin Sans.

## Weights

![Nǐ hǎo, shìjiè in all eight weights, upright and italic](documentation/images/weights.png)

## Pinyin characters

![All pinyin vowels with their tone marks, in lower and upper case](documentation/images/glyphs.png)

The last row is the rare syllable *ê* (欸). Its circumflex is part of the letter, not a tone, so the tone mark goes on top of it: *ê̄ ế ê̌ ề*.

### Single-storey a and g

Chinese textbooks usually print pinyin with a single-storey *a* and *g*, as in handwriting, and so does Pinyin Sans. The double-storey letters of IBM Plex Sans are still there, as OpenType stylistic sets `ss01` (*a*) and `ss02` (*g*):

![gāng gǎng with the default single-storey letters, and with the double-storey a and g](documentation/images/alternates.png)

```css
.pinyin { font-feature-settings: "ss01", "ss02"; }
```

## Install

Download this repository (**Code → Download ZIP**), or only the files you need from [`fonts/ttf`](fonts/ttf).

- **macOS:** select the TTF files, double-click them and choose *Install*.
- **Windows:** select the TTF files, right-click and choose *Install*.
- **Linux:** copy the TTF files to `~/.local/share/fonts` and run `fc-cache -f`.

### On a website

Copy the [`fonts`](fonts) folder to your site and link the stylesheet. Browsers download only the styles that a page uses, at about 70 KB each.

```html
<link rel="stylesheet" href="/fonts/pinyin-sans.css">
```

```css
.pinyin { font-family: "Pinyin Sans", sans-serif; font-weight: 500; }
```

## What is in this repository

| Path | Contents |
|---|---|
| [`fonts/ttf`](fonts/ttf) | fonts for the desktop |
| [`fonts/woff2`](fonts/woff2) | fonts for the web |
| [`fonts/pinyin-sans.css`](fonts/pinyin-sans.css) | `@font-face` rules for all 16 styles |
| [`documentation/specimen.html`](documentation/specimen.html) | the specimen that the images on this page come from |
| [`scripts/build-images.sh`](scripts/build-images.sh) | renders those images again |
| [`scripts/derive-from-1.000.py`](scripts/derive-from-1.000.py) | made version 1.100 from the 1.000 TTF files |
| [`FONTLOG.txt`](FONTLOG.txt) | version history |

There are no separate design sources: the TTF files are the originals, and any font editor can open them.

## Contributing

Bug reports are welcome. Please include the syllable, the weight, the size, and a screenshot if you can.

## Credits

IBM Plex Sans was designed by Mike Abbink, Paul van der Laan and Pieter van Rosmalen, and produced with Bold Monday. Nearly everything in Pinyin Sans is their work.

Pinyin Sans is an independent project. It is not an IBM product and is not endorsed by IBM.

## License

Pinyin Sans is licensed under the [SIL Open Font License 1.1](OFL.txt), like IBM Plex. You may use it in anything, including commercial work, and you may change it and share it. You may not sell the fonts on their own, and modified versions must keep this license and may not use the reserved name "Plex".
