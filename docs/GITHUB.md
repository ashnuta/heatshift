# Put the project on GitHub

The professor should see `README.md` at the repository root, with its figures
and animation loading. A separate PDF or slide deck is not the presentation.

## Browser upload

1. Sign in as [ashnuta](https://github.com/ashnuta) and [create a repository named
   `heatshift`](https://github.com/new?name=heatshift). Choose public if you want
   the professor to open it directly on his laptop. A private repository needs
   explicit access for him. Leave the generated README option unchecked.
2. Open the new repository's **uploading an existing file** link.
3. Open the extracted `heatshift` folder on your laptop. Upload its contents,
   including `README.md`, `Makefile`, `requirements.txt`, `src`, `tests`, `scripts`,
   `docs`, `assets`, `results`, and `.github`. Do not upload the ZIP itself or
   place an extra `heatshift` folder above the README.
4. Commit the uploaded files. Open the repository homepage and check the GIF,
   comparison chart, model link, and source files. If `.github/workflows/ci.yml`
   uploaded correctly, the Actions tab will run the numerical/parallel checks.
5. After Discovery runs are verified, upload their selected outputs and update
   the performance section. Keep local and Discovery results labeled separately.

If the repository name is available, its URL will be
`https://github.com/ashnuta/heatshift`. The repository must actually be created
and its files uploaded before that is a submission link.

For larger updates, Git or GitHub Desktop is easier than repeated browser uploads.
Do not include compiled binaries, private credentials, or the professor's
assignment PDF in the repository. The provided ZIP contains none of these.

The final submission is the repository URL on Brightspace by December 11, 2026.
For the one-minute class presentation, use the repository homepage and the
walkthrough in `docs/PRESENTATION.md`.
