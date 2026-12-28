# Working on this fork

This is a fork of [manv213/travelease](https://github.com/manv213/travelease).
We build our feature here, then open one pull request back to the original repo.

## Branches

| Branch | Purpose |
| --- | --- |
| `main` | Mirrors the original repo's `main`. Don't commit to it directly. |
| `develop` | Our shared branch. Finished work is merged here. |
| `feature/<short-name>`, `fix/<short-name>` | One person's piece of work, branched from `develop`. |

## First-time setup

You need Node.js 20 or newer and Python 3.

```bash
git clone https://github.com/MebinJames/travelease.git
cd travelease
git remote add upstream https://github.com/manv213/travelease.git
git switch develop

npm install

python3 -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt

cp .env.example .env           # then fill in your own keys
```

See [README.md](README.md) for how to run the app. Run the backend from the
`backend` folder, because it looks for `../.env`. The frontend expects the
backend at `http://localhost:8000`.

## Daily workflow

1. Start from the latest `develop`:

   ```bash
   git switch develop
   git pull
   git switch -c feature/my-change
   ```

2. Commit in small steps, then push:

   ```bash
   git push -u origin feature/my-change
   ```

3. Open a pull request into `develop` **on this fork**. GitHub suggests the
   original repo by default, so set the base repository to
   `MebinJames/travelease` and the base branch to `develop`. With the GitHub CLI:

   ```bash
   gh pr create --repo MebinJames/travelease --base develop
   ```

4. The other person reviews and merges it. Delete the branch afterwards.

Agree on who is changing what before you start. `src/App.jsx` and
`backend/geo_engine.py` hold a lot of the app, so conflicts are likely there.

## Before you open a pull request

- `npm run build` passes.
- You ran the app and tried your change.
- No keys, passwords or `.env` files are in the diff.
- New environment variables are listed in `.env.example`.
- New Python packages are in `backend/requirements.txt`.

## Keeping up with the original repo

Do this regularly, and always before the final pull request:

```bash
git fetch upstream
git switch main
git merge --ff-only upstream/main
git push origin main

git switch develop
git pull
git merge main
git push origin develop
```

## Sending the feature to the original repo

When `develop` is ready and up to date, open a pull request from
`MebinJames:develop` to `manv213:main`. This file is about our fork, so remove
it from `develop` first unless the owner wants to keep it.
