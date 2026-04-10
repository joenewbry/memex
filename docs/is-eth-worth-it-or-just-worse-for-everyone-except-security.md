# Is Ethereum Worth It, or Just Worse for Everyone Except Security?

## The Core Question

The previous doc (`does-this-run-on-ethereum.md`) analyzes costs and protocols
but dodges the real question: **does any of this actually help developers build
things, or does it just make everything harder?**

Memex is a local-first tool. You run it on your machine. It captures your screen,
records your audio, stores vectors in ChromaDB, and exposes an MCP server. The
entire value proposition is that it works — today, on your laptop, without
configuration hell.

Now someone says "put it on Ethereum" and suddenly:
- Every user needs a wallet
- Every user pays gas to do... what exactly?
- The developer has to learn Solidity, deploy contracts, manage ABIs
- The UX gets worse for 100% of users

**What does the user get in return?** Security and immutability. But security
against what? And immutability of what?

## The Priests vs. Scientists Problem

Blockchain culture has a pattern that looks like religion:

1. Start with an **unfalsifiable axiom**: "Trustlessness is always better"
2. Demand **costly rituals**: wallet setup, gas fees, seed phrase management
3. Punish **heretics**: "If you don't decentralize, you don't get it"
4. Promise **salvation**: "When adoption comes, this will all make sense"

Science works differently. You ask: what problem do I have? What's the simplest
thing that solves it? Does it actually work when I try it?

The scientific question for Memex:

> I want people to share their Memex data with teammates. What's the
> simplest way to do that?

The blockchain answer: deploy a smart contract, issue DIDs, set up payment
channels, run a node, and oh by the way every user needs MetaMask.

The engineering answer: make an API call with an auth token.

## What Does Ethereum Actually Give Memex?

Let's be specific. The claimed benefits:

### "Tamper-proof audit trails"

**Who is tampering?** This is a tool for small teams where people voluntarily
share their screen history. If Alice queries Bob's Memex and Bob wants to lie
about it... why? And who cares? The threat model here is "coworker lies about
asking a question," which is solved by Slack existing.

If you genuinely need audit trails, append-only logs with signatures work.
Zero infrastructure, zero cost, offline-capable. You don't need global consensus
to prove Alice asked Bob a question.

### "Decentralized identity"

**Decentralized from what?** There's no central authority to decentralize from.
Each Memex node already IS the authority on its own data. "Identity" in this
context means "I know who's asking" — which is an API key, an SSH key, or a
signed token. Not a blockchain address.

The wallet-as-identity model is actively worse for onboarding:
- "Install MetaMask" → 80% of developers leave
- "Back up your seed phrase" → 50% of the remainder leave
- "Buy some ETH for gas" → most of whoever's left leaves
- Net result: only crypto-native people use your tool

### "Micropayments for queries"

**Nobody wants to pay gas to ask their teammate a question.** The free tier
workaround in the previous doc proves the point — the first thing you do with
micropayments is make them free, because charging for basic functionality kills
adoption.

If you want to monetize later, Stripe charges 2.9% + $0.30. That's "expensive"
by crypto standards but it takes 5 minutes to integrate and 0 minutes for the
user to set up a wallet.

### "Smart contract logic for access control"

**A config file does this.** `memex config --allow-team engineering` is simpler,
faster, more debuggable, and modifiable without deploying a contract. If the
rules change, you edit the config. You don't need to audit a Solidity contract
to figure out why Carol can't query Dave.

## The Real Obstacle: Getting Anything to Work at All

The Memex roadmap right now:

1. Screen capture → works
2. Audio recording → just built
3. OCR + vector search → works
4. AI chat over your data → works
5. Multi-machine sync → not built
6. Team sharing → not built
7. Org-level queries → not built

Items 5-7 are the actual hard problems. They require:
- Network discovery (how does my Memex find yours?)
- Authentication (are you allowed to query me?)
- Data federation (query across multiple nodes)
- Conflict resolution (what if we're both offline?)

These are distributed systems problems, not blockchain problems. Every one of
them is solved by existing technology: mDNS/DNS-SD for discovery, mutual TLS
or API keys for auth, federated queries for data, CRDTs for conflicts.

Adding Ethereum to this list doesn't remove any of the above work. It adds a
parallel stack you also have to build and maintain, plus wallet UX, plus gas
costs, plus smart contract security audits.

## Does Blockchain Help Growth?

### The argument for

- **Network effects**: tokens can incentivize early adoption
- **Composability**: other dApps can integrate permissionlessly
- **Community**: crypto-native users are vocal evangelists

### The reality

| Project | Used blockchain | Growth driver |
|---------|----------------|---------------|
| Notion | No | UX, templates, word of mouth |
| Obsidian | No | Local-first, plugin ecosystem |
| Roam Research | No | Twitter community, bidirectional links |
| Mirror.xyz | Yes (Ethereum) | Writing quality, crypto-native audience |
| Ceramic | Yes (sort of) | Developer tooling, not end-user adoption |
| Farcaster | Yes (OP Mainnet) | Social features, Warpcast app UX |
| Lens Protocol | Yes (Polygon) | Struggled — wallet requirement killed casual adoption |

Farcaster is the strongest counter-example — it uses on-chain identity and has
grown. But Farcaster's growth came from the Warpcast *app* being good, not from
being on-chain. They deliberately hide the blockchain from users. Most Warpcast
users don't know or care that their account is an on-chain ID.

Lens Protocol is the cautionary tale. Requiring a wallet to create a profile
limited it to crypto-native users. It has good tech and almost no mainstream
adoption.

**Pattern: blockchain-based apps that grow do so by hiding the blockchain.**
Which raises the question: if you have to hide it for people to use it, why
is it there?

## When Blockchain Would Actually Matter

There's a real scenario where this flips:

**If Memex becomes a protocol, not just a product.** If thousands of independent
Memex nodes want to interoperate without any central coordinator, and if there's
a marketplace for data access, then you need:
- A shared registry of nodes (on-chain makes sense)
- Payment settlement across untrusted parties (payment channels make sense)
- Reputation that can't be gamed by a single operator (on-chain makes sense)

But this is the "10,000 users" problem. You don't have it yet. Optimizing for
trustless coordination when you have 1-10 users is premature at best and
actively harmful at worst (because it makes the 1-to-10-user experience worse).

## Recommendation

### Now: Don't touch Ethereum

- Use API keys or signed tokens for auth
- Use HTTPS for transport
- Use a simple config for access control
- Focus engineering time on multi-machine sync and team sharing

### If you need audit trails

- Append-only log files, signed with ed25519 keys
- Each node generates a keypair on first run
- Queries and responses are signed by both parties
- Zero cost, zero infrastructure, works offline

### If you need payments later

- Stripe or Lemonsqueezy for subscriptions
- Usage-based billing via your own API
- Don't make users set up wallets

### If you reach protocol scale (1000+ independent nodes)

- Revisit on-chain node registry (Base L2, minimal)
- Payment channels for cross-org micropayments
- On-chain reputation aggregates
- But still: hide it from users. No wallet setup in the default flow.

## TL;DR

Ethereum solves trust problems between strangers. Memex, right now, serves
individuals and small teams who already trust each other. Adding blockchain
increases complexity, worsens onboarding, costs real money in gas, and solves
a problem you don't have. The bigger risk isn't "someone tampers with the audit
log" — it's "the product doesn't work well enough for anyone to care about
the audit log."

Ship features. Grow users. Add crypto later if the trust model demands it.
