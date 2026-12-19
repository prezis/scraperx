# Publishing prezis-scraperx

The distribution is `prezis-scraperx`. Its CLI and Python module are both
`scraperx`. Another project owns the distribution name `scraperx`.

## First publication

Sign in to [PyPI publishing settings](https://pypi.org/manage/account/publishing/)
with a verified account and two-factor authentication. Add a pending GitHub
publisher for the first release. For subsequent releases check the project's
Publishing settings.

| Field | Value |
| --- | --- |
| PyPI project | `prezis-scraperx` |
| Owner | `prezis` |
| Repository | `scraperx` |
| Workflow | `publish.yml` |
| Environment | `pypi` |

[PyPI creates the project on first use](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/).
A pending publisher does not reserve a name. Keep credentials out of the repository.

## Release checks

1. Confirm the version, changelog, CI and intended commit. Inspect the source archive and wheel for unintended files and private data.
2. In GitHub Actions select **Publish to PyPI** and **Run workflow** on `main`. This path needs no tag. A `v*` tag also triggers publishing. Tags containing `-rc` use the separate TestPyPI environment `test-pypi`.
3. Check the workflow outcome and [PyPI release files](https://pypi.org/project/prezis-scraperx/#files). Compare the SHA-256 digests against the workflow artifact. Published filenames cannot be reused.
4. Test outside the checkout in a fresh virtual environment. Replace the example version for later releases.

```bash
python -m pip install --no-cache-dir --index-url https://pypi.org/simple prezis-scraperx==1.14.0
python -m pip check
python -I -c 'import scraperx; print(scraperx.__version__)'
scraperx github --help
```
