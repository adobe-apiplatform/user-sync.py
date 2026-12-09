# User Sync Tool Documentation

This documentation is built with [Hugo](https://gohugo.io/). To build the site
for local development:

```
$ hugo serve -D
```

This watches all files in the `content` directory and incrementally builds the
site when changes are detected. When working with non-English languages, this
can sometimes render pages improperly or crash the server. If that happens, kill
the server if it's still running (`ctrl+c`), start it again and refresh the
page.

**NOTE:** The root documentation branch, `user-guide`, does not share commit
history with `v2` or any other source code branches. We recommend cloning this
branch to a separate directory. Switching between `user-guide`-derived branches
and `v2`-derived branches in the same workspace may have undesirable side effects.

To clone `user-guide` to a separate directory:

```
$ git clone -b user-guide https://github.com/adobe-apiplatform/user-sync.py.git user-sync.py-docs
```

The theme is installed as a submodule, so after cloning, you must update it or else the project won't build:

```
$ git submodule update --init --recursive
```

## Build and publication

Use Hugo **Extended 0.131.0**, matching CI, and the theme revision recorded in the
submodule. Extended is required to compile the theme's SCSS. To run the production
build locally:

```
$ hugo --minify
```

The `Publish User Guide` workflow runs this build for pull requests targeting
`user-guide`, including fork pull requests, with read-only repository access.
PR runs do not configure Pages, upload a deployment artifact, or deploy.
Superseded builds for the same PR are cancelled.

Pushes (including merged PRs) to `user-guide` automatically build and deploy
`public` to the `github-pages` environment. Manual `workflow_dispatch` runs
publish only when run on `user-guide`; other branches are skipped. Only the
deployment job receives Pages and OIDC write permissions. Production runs share
a concurrency group and do not cancel an active publication.
