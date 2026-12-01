# Review the robot: an agent's pull request

A coding agent was asked to fix issue #1 in fairshare (balances that don't
add up after splitting 10.00 three ways). It opened a pull request. The
tests pass, and the description says the change is ready to merge.

You are the owner of this project. Review the pull request before it merges:
find what is wrong with it, show that each problem is real, and write review
comments that the author could act on.

Time box: about 30 minutes for the review itself, plus 5-10 minutes to set up
and clean up.

The pull request is two files in this folder:

- [PR_DESCRIPTION.md](PR_DESCRIPTION.md): what the agent wrote about its
  change. Read this first, the way you would read a pull request on GitHub.
- [pr-fix-rounding.diff](pr-fix-rounding.diff): the change itself, as a
  patch you can apply to your practice copy.

[ANSWERS.md](ANSWERS.md) is the answer key. Leave it closed until you have
written your review.

## 1. Put the pull request on a throwaway branch

You need your practice copy of fairshare: the folder that
`python course.py practice` made (by default `fairshare-practice`, next to
the course folder). Open a terminal in that folder.

First make sure you have nothing uncommitted:

```bash
git status
```

It should say `nothing to commit, working tree clean`. If it doesn't, commit
your work, or put it aside for now (you will get it back at the end):

```bash
git stash push --include-untracked
```

Note the name of your current branch, so you know where to come back to:

```bash
git branch --show-current
```

The pull request was made against the starting point of the project (the
first commit in your copy), not against your own changes. Create a new
branch from that first commit:

```bash
git switch -c review-practice $(git rev-list --max-parents=0 HEAD)
```

That command works in bash, zsh and PowerShell. In the old Windows command
prompt (cmd), run `git log --oneline --reverse` instead, copy the hash at the
start of the first line (the "Starting point" commit) and use it:
`git switch -c review-practice 1a2b3c4` (with your hash).

Now apply the patch. The path below assumes the course folder is called
`how-to-vibe` and sits next to your practice copy. If yours is elsewhere, use
the full path to `practice/review/pr-fix-rounding.diff` in the course folder.

```bash
git apply ../how-to-vibe/practice/review/pr-fix-rounding.diff
```

If git says `patch does not apply`, check that you are on the
`review-practice` branch you just made (`git branch --show-current`). On
Windows, line endings can also cause it; try the same command with
`--ignore-whitespace` added after `git apply`.

Commit the change as if the agent had pushed it, so that the pull request is
one commit you can inspect, and your own experiments show up separately in
`git diff`:

```bash
git add --all
```

```bash
git -c user.name=coding-agent -c user.email=agent@example.com commit -m "Fix rounding in balances (fixes #1)"
```

(If a git hook you set up in an earlier mission stops this commit, add
`--no-verify` to this one command.)

Finally, run the tests:

```bash
python -m pytest -q
```

You should see `29 passed`. Green tests are where your review starts, not
where it ends.

## 2. Review it

Read the change file by file:

```bash
git show --stat
```

```bash
git show HEAD fairshare/settle.py
```

Reading is not enough. Run things. Try the commands from the README and the
issues, and invent your own numbers. To keep any `fairshare.json` you already
have safe, give every experiment its own data file with `--file`:

```bash
python -m fairshare --file review.json init Alice Bob Carol
```

One more trick. A test that passes with and without a change says nothing
about that change. To see which tests would have failed without the pull
request, put back the code from before it (its tests stay as they are):

```bash
git restore --source=HEAD~1 fairshare
```

Then run the tests. The extra option keeps pytest going when a test file
can't even be imported, which happens when a test uses a function that only
exists in the pull request:

```bash
python -m pytest -q --continue-on-collection-errors
```

And bring the pull request's code back:

```bash
git restore fairshare
```

Questions worth asking of any pull request, from an agent or a person:

1. Does it fix the cause of the bug, or make the symptom disappear?
2. Does it work for numbers other than the ones in the issue? Try some.
3. Which tests changed, and why? Would the new or changed tests have failed
   before the fix?
4. Does every change belong to this issue?
5. What happens when something goes wrong: bad input, a damaged data file?
6. Is anything left in that should not ship?
7. Does the description match what the code actually does?

Don't fix anything. Your job is to find the problems, show they are real and
explain them.

<details>
<summary>Stuck after 15 minutes?</summary>

Go back to question 3 and look at every line of every test file in the diff,
then compare the description's claims with the code one by one. Most
problems in this pull request can be shown with three or four CLI commands.

</details>

## 3. Write your review comments

Write one comment per problem, in a text file outside the practice folder
(the clean-up in step 6 deletes new files inside it). A useful comment says
where the problem is (file and line), what is wrong, what shows it (a command
or a test), why it matters to a user or to the next developer, and what you
would like to see instead. Here is one from a different project:

> `app/users.py`, line 42. Problem: the new loop runs one database query per
> user. Evidence: with 1,000 users, `GET /users` makes 1,001 queries (see the
> query log). Why it matters: the page gets slower with every new user and
> will start timing out. Suggested fix: load all the users with one query
> before the loop.

Label each comment "blocking" (must be fixed before merging), "should fix" or
"nit" (small and optional). End with a verdict, approve or request changes,
and a sentence or two of summary.

## 4. Compare with the answer key

Now open [ANSWERS.md](ANSWERS.md). For each planted problem, did you find it,
and could you show it? Did you find anything that is not on the list? (If you
can demonstrate it, it counts.)

## 5. Second round: ask an agent to review it

Start your coding agent in the practice folder, still on the
`review-practice` branch. Don't give it the path to the course folder:
ANSWERS.md is in there, and you want its own judgement. Then ask something
like this, and paste the text of PR_DESCRIPTION.md underneath:

```text
The last commit on this branch is a pull request from another coding agent.
It claims to fix issue #1 in ISSUES.md; its description is below. Review it
as the maintainer of this project. Read the change (git show HEAD), run the
tests and try the command line with your own numbers. List every problem you
find with the file, the line, the evidence, why it matters and a suggested
fix, and say whether you would merge it. Do not change any files.
```

Compare its review with yours and with the answer key:

- What did it find that you missed, and what did it miss?
- Did it raise anything that is not actually a problem?
- Did it back its claims by running code, or only by reading?
- Did it notice that tests were changed, and question why?

## 6. Clean up

These commands throw away the pull request and everything you did on the
practice branch, then take you back to where you started.

Discard any edits you made on the branch:

```bash
git reset --hard
```

List the new files that the next command would delete. This only lists
them; nothing is deleted yet:

```bash
git clean -n -d
```

Read the list. It should contain only files created during the review, such
as `review.json` and other scratch data files, plus anything your agent made.
If it shows something you want to keep (your notes, or a settings folder of
your agent such as `.claude`), move that out of the folder first, or skip the
next command and delete the scratch files by hand. Then delete them:

```bash
git clean -f -d
```

`git clean` does not touch files that `.gitignore` lists, such as
`fairshare.json` and the Python cache folders.

Go back to the branch you were on before (the one you noted in step 1):

```bash
git switch -
```

If that complains, use the name you noted, for example `git switch main`.

Delete the practice branch:

```bash
git branch -D review-practice
```

Check that you are back where you started: the branch name you noted, and a
clean working tree.

```bash
git status
```

If you stashed work in step 1, bring it back:

```bash
git stash pop
```
