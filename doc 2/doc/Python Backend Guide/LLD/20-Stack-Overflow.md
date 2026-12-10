# LLD 20 — Stack Overflow (Q&A site) + Tag Autocomplete

*Matches HLD guide: `Part 3/36. Stack OverFlow.pdf`; tag autocomplete relates to `Part 3/40. Typeahead.pdf`.*

## Requirements
- Users post **questions** (title, body, tags), **answers**, and **comments** on either.
- **Vote** up/down on questions and answers (one vote per user per post; can change or retract). Can't vote on your own post.
- **Reputation**: +10 per upvote on an answer, +5 on a question, −2 per downvote; +15 when your answer is **accepted**. Voting down costs the voter −1.
- **Privileges** by reputation: downvote needs 125, comment needs 50 (posting needs 1).
- Question owner **accepts** one answer.
- **Search** by tag and keyword; list questions sorted by votes or newest.
- **Tag autocomplete** by prefix, ranked by popularity.
- **Badges**: e.g. "Nice Answer" at score 3 (Observer on vote events).

## Entities
| Entity | Responsibility |
|---|---|
| `User` | id, name, reputation, badges |
| `Post` (base) | id, author, body, created, votes map, comments |
| `Question(Post)` | title, tags, answers, accepted answer |
| `Answer(Post)` | question |
| `Comment` | author, text |
| `Tag` trie (`TagTrie`) | prefix → top tags by count |
| `ReputationPolicy` | Strategy for points |
| `BadgeService` | Observer on events |
| `QAService` | facade |

## Code

```python
from __future__ import annotations

import itertools
from collections import defaultdict
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable


class QAError(Exception): ...


class Vote(Enum):
    UP = 1
    DOWN = -1


@dataclass
class User:
    id: str
    name: str
    reputation: int = 1
    badges: list[str] = field(default_factory=list)


@dataclass
class Comment:
    author: User
    text: str


@dataclass
class Post:
    id: int
    author: User
    body: str
    created: int
    votes: dict[str, Vote] = field(default_factory=dict)
    comments: list[Comment] = field(default_factory=list)

    @property
    def score(self) -> int:
        return sum(v.value for v in self.votes.values())


@dataclass
class Question(Post):
    title: str = ""
    tags: list[str] = field(default_factory=list)
    answers: list[Answer] = field(default_factory=list)
    accepted: Answer | None = None


@dataclass
class Answer(Post):
    question: Question | None = None


class TrieNode:
    __slots__ = ("children", "tags")

    def __init__(self) -> None:
        self.children: dict[str, TrieNode] = {}
        self.tags: set[str] = set()               # all tags passing through this prefix


class TagTrie:
    def __init__(self) -> None:
        self.root = TrieNode()
        self.count: dict[str, int] = defaultdict(int)

    def add(self, tag: str) -> None:
        self.count[tag] += 1
        node = self.root
        for ch in tag:
            node = node.children.setdefault(ch, TrieNode())
            node.tags.add(tag)

    def suggest(self, prefix: str, k: int = 3) -> list[str]:
        node = self.root
        for ch in prefix.lower():
            node = node.children.get(ch)
            if node is None:
                return []
        return sorted(node.tags, key=lambda t: (-self.count[t], t))[:k]


class ReputationPolicy:
    UPVOTE = {"Question": 5, "Answer": 10}
    DOWNVOTE_RECEIVED = -2
    DOWNVOTE_COST = -1
    ACCEPTED = 15
    NEED = {"post": 1, "comment": 50, "downvote": 125}

    def delta_for_author(self, post: Post, vote: Vote) -> int:
        return self.UPVOTE[type(post).__name__] if vote is Vote.UP else self.DOWNVOTE_RECEIVED


class QAService:
    def __init__(self) -> None:
        self.users: dict[str, User] = {}
        self.posts: dict[int, Post] = {}
        self.tags = TagTrie()
        self.rep = ReputationPolicy()
        self.listeners: list[Callable[[str, Post], None]] = []
        self._ids = itertools.count(1)
        self._clock = itertools.count(1)

    def _require(self, u: User, action: str) -> None:
        need = self.rep.NEED[action]
        if u.reputation < need:
            raise QAError(f"{u.name} needs {need} reputation to {action} (has {u.reputation})")

    def _emit(self, event: str, post: Post) -> None:
        for fn in self.listeners:
            fn(event, post)

    def add_user(self, uid: str, name: str, rep: int = 1) -> User:
        self.users[uid] = User(uid, name, rep)
        return self.users[uid]

    def ask(self, uid: str, title: str, body: str, tags: list[str]) -> Question:
        u = self.users[uid]
        self._require(u, "post")
        if not 1 <= len(tags) <= 5:
            raise QAError("a question needs 1-5 tags")
        q = Question(next(self._ids), u, body, next(self._clock), title=title, tags=[t.lower() for t in tags])
        for t in q.tags:
            self.tags.add(t)
        self.posts[q.id] = q
        return q

    def answer(self, uid: str, qid: int, body: str) -> Answer:
        u, q = self.users[uid], self.posts[qid]
        self._require(u, "post")
        a = Answer(next(self._ids), u, body, next(self._clock), question=q)
        q.answers.append(a)
        self.posts[a.id] = a
        return a

    def comment(self, uid: str, post_id: int, text: str) -> None:
        u = self.users[uid]
        self._require(u, "comment")
        self.posts[post_id].comments.append(Comment(u, text))

    def vote(self, uid: str, post_id: int, vote: Vote | None) -> int:
        """vote=None retracts. Changing a vote first undoes the old one."""
        voter, post = self.users[uid], self.posts[post_id]
        if post.author is voter:
            raise QAError("can't vote on your own post")
        if vote is Vote.DOWN:
            self._require(voter, "downvote")
        old = post.votes.pop(uid, None)
        if old:
            post.author.reputation -= self.rep.delta_for_author(post, old)
            if old is Vote.DOWN:
                voter.reputation -= self.rep.DOWNVOTE_COST
        if vote:
            post.votes[uid] = vote
            post.author.reputation += self.rep.delta_for_author(post, vote)
            if vote is Vote.DOWN:
                voter.reputation += self.rep.DOWNVOTE_COST
        self._emit("vote", post)
        return post.score

    def accept(self, uid: str, answer_id: int) -> None:
        a = self.posts[answer_id]
        q = a.question
        if q.author.id != uid:
            raise QAError("only the asker can accept")
        if q.accepted is a:
            return
        if q.accepted:
            q.accepted.author.reputation -= self.rep.ACCEPTED
        q.accepted = a
        if a.author is not q.author:
            a.author.reputation += self.rep.ACCEPTED
        self._emit("accept", a)

    def search(self, tag: str | None = None, keyword: str | None = None, sort: str = "votes") -> list[str]:
        qs = [p for p in self.posts.values() if isinstance(p, Question)]
        if tag:
            qs = [q for q in qs if tag.lower() in q.tags]
        if keyword:
            kw = keyword.lower()
            qs = [q for q in qs if kw in q.title.lower() or kw in q.body.lower()]
        key = (lambda q: (-q.score, -q.created)) if sort == "votes" else (lambda q: -q.created)
        return [q.title for q in sorted(qs, key=key)]


class BadgeService:
    def __init__(self, svc: QAService):
        svc.listeners.append(self.on_event)

    def on_event(self, event: str, post: Post) -> None:
        u = post.author
        if event == "vote" and isinstance(post, Answer) and post.score >= 3 and "Nice Answer" not in u.badges:
            u.badges.append("Nice Answer")
        if event == "accept" and "Scholar" not in post.question.author.badges:
            post.question.author.badges.append("Scholar")


def main() -> None:
    qa = QAService()
    BadgeService(qa)
    asha = qa.add_user("u1", "Asha")
    ravi = qa.add_user("u2", "Ravi", rep=200)
    meera = qa.add_user("u3", "Meera", rep=60)
    li = qa.add_user("u4", "Li", rep=130)
    sam = qa.add_user("u5", "Sam", rep=10)

    q1 = qa.ask("u1", "How does the GIL work?", "Threads in CPython...", ["python", "gil", "concurrency"])
    q2 = qa.ask("u3", "asyncio vs threads", "When to use asyncio?", ["python", "asyncio"])
    q3 = qa.ask("u2", "Postgres index not used", "EXPLAIN shows seq scan", ["postgresql", "performance"])
    qa.ask("u4", "pytest fixtures scope", "session vs module", ["python", "pytest"])

    a1 = qa.answer("u2", q1.id, "The GIL lets one thread run bytecode at a time...")
    a2 = qa.answer("u3", q1.id, "Use multiprocessing for CPU work.")

    for voter in ("u3", "u4", "u5"):
        qa.vote(voter, a1.id, Vote.UP)
    qa.vote("u2", q1.id, Vote.UP)
    qa.vote("u4", a2.id, Vote.DOWN)
    try:
        qa.vote("u5", a2.id, Vote.DOWN)
    except QAError as e:
        print("sam:", e)
    try:
        qa.vote("u2", a1.id, Vote.UP)
    except QAError as e:
        print("ravi:", e)

    qa.vote("u4", a2.id, Vote.UP)              # Li changes mind: down -> up
    qa.accept("u1", a1.id)
    try:
        qa.comment("u5", q1.id, "+1")
    except QAError as e:
        print("sam:", e)
    qa.comment("u3", q1.id, "Python 3.13 has a free-threaded build too.")

    print(f"a1 score {a1.score}, a2 score {a2.score}, q1 score {q1.score}")
    for u in (asha, ravi, meera, li, sam):
        print(f"  {u.name:<6} rep {u.reputation:>4}  badges {u.badges}")

    print("tag 'python' by votes:", qa.search(tag="python"))
    print("keyword 'index':", qa.search(keyword="index"))
    print("autocomplete 'p':", qa.tags.suggest("p"))
    print("autocomplete 'py':", qa.tags.suggest("py"))
    print("autocomplete 'as':", qa.tags.suggest("as"), "| 'z':", qa.tags.suggest("z"))


if __name__ == "__main__":
    main()
```

Output:

```
sam: Sam needs 125 reputation to downvote (has 10)
ravi: can't vote on your own post
sam: Sam needs 50 reputation to comment (has 10)
a1 score 3, a2 score 1, q1 score 1
  Asha   rep    6  badges ['Scholar']
  Ravi   rep  245  badges ['Nice Answer']
  Meera  rep   70  badges []
  Li     rep  130  badges []
  Sam    rep   10  badges []
tag 'python' by votes: ['How does the GIL work?', 'pytest fixtures scope', 'asyncio vs threads']
keyword 'index': ['Postgres index not used']
autocomplete 'p': ['python', 'performance', 'postgresql']
autocomplete 'py': ['python', 'pytest']
autocomplete 'as': ['asyncio'] | 'z': []
```

## Design decisions
- **`Post` base class** for questions and answers: votes, comments, score live in one place.
- **Votes as a map user → vote** guarantees one vote per user and makes change/retract an "undo then apply".
- **Reputation and privileges in a policy object**: numbers change often; the rest of the code doesn't.
- **Badges via Observer**: new badges are new listeners, no edits to voting code.
- **Trie with per-node tag sets**: prefix lookup is O(len(prefix)); ranking by count happens on the (small) candidate set. For huge vocabularies, store only top-k per node.

## Follow-up questions
- **Search at scale**? Elasticsearch / Postgres full-text with ranking by votes + recency.
- **Hot questions list**? Score = votes / (age + 2)^1.5, recomputed periodically and cached.
- **Duplicate detection**? Embeddings/TF-IDF similarity on title at ask time.
- **Vote fraud** (serial voting)? Detect patterns per voter→author pair and reverse.
