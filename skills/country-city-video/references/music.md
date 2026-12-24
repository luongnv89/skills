# Music

The reference format's energy comes from the music. Use only recordings whose **recording** licence is public domain, CC0 or CC BY (the composition is public domain when the composer died more than 70 years ago). Never take a soundtrack from the user's reference video or a commercial track.

## Choosing pieces

Match the place: a composer from that country when one fits, otherwise a well-known public-domain piece with the right mood.

| Place | Upbeat | Calm |
|---|---|---|
| France / Paris | Offenbach, *Galop infernal* (can-can); Bizet, *Carmen* | Debussy, *Clair de lune*; Satie, *Gymnopédie No. 1* |
| Italy | Rossini, *William Tell* overture finale | Puccini arias (instrumental) |
| Spain | Bizet, *Carmen*; Albéniz, *Asturias* | Tárrega, *Recuerdos de la Alhambra* |
| Austria / Vienna | Strauss II, *Radetzky March*, *Blue Danube* | Mozart, *Eine kleine Nachtmusik* (Romanze) |
| Germany | Brahms, *Hungarian Dance No. 5* | Bach, *Air on the G String* |
| Anywhere else | Grieg, *In the Hall of the Mountain King* | Satie, *Gymnopédies* |

For a country with a living folk tradition and no public-domain recording found, fall back to the table's "Anywhere else" row and say so.

## Steps

1. `ccvideo music-search "<piece> <composer>"` lists usable recordings (licence filtered, ≥25 s). Search terms are matched against file names, so try the piece's other names.
2. Prefer orchestral or piano recordings with clean audio; avoid vocal recordings unless the mood needs them.
3. `ccvideo music <work dir> --track "File:<exact title>" --label <name>` downloads Wikimedia's MP3 copy (falling back to the original), picks the start at the onset with the loudest following window, fades out the last 1.6 s and normalises to −14 LUFS. The credit names the author as listed on Commons, which may be the uploader rather than the performer; say so in the report.
4. If the user says the cut sounds wrong, rerun with `--start <seconds>`.
5. To use the user's own track: `--track /path/file.mp3 --license "<licence they state>" --author "<artist>"`.

## Downloaded or supplied

`ccvideo music` saves a Commons track in `music/`. A user's track is read from its own path, never copied, but the user may keep it in `music/` too. Before deleting a file there, decide which it is:

- **Downloaded in this run:** you passed its `File:` title, and the file was not in the `ls -A <work dir>/music` list taken before the first `ccvideo music` command. The command reuses a file that already has the name, so the title alone proves nothing. The file name is the title without `File:`, with every character other than a letter, digit, `_`, `.` or `-` replaced by `_`, plus `.mp3` when Wikimedia's MP3 copy was used. A command that failed after the download leaves the file too, and a cut-off download leaves the same name plus `.part`.
- **Probably downloaded in an earlier run:** an entry under `music_credits` in `plan.json` has a Commons page as `url`, and its `work` gives the file name by the same rule. The user may have put it there, so name the file with its size under Decision and delete it only on the user's yes.
- **Supplied by the user:** its entry has an empty `url`. Never delete it.
- **No entry matches:** origin unknown. List it as that, and delete it only when the user names it.
