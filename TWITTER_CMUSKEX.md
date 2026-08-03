🚀 **Introducing cmuskex - Twitter/X from your Terminal**

Built on Cortex. Inspired by emusks.

---

**What is cmuskex?**

cmuskex is a reverse-engineered Twitter/X CLI client that lives inside Cortex. Control your entire Twitter experience from the terminal - no browser needed.

```
cortex twitter login --token YOUR_AUTH_TOKEN
cortex twitter post "Hello from cmuskex! 🚀"
cortex twitter timeline
cortex twitter search "AI agents" --latest
cortex twitter user elonmusk
```

---

**Authentication**

Two login methods supported:

1. **Auth Token** (simplest)
```bash
cortex twitter login --token YOUR_AUTH_TOKEN
```

2. **Username/Password** (full flow)
```bash
cortex twitter login --user YOUR_USERNAME --pass YOUR_PASSWORD
```

Supports:
- 2FA codes
- Email verification
- Phone verification
- Auto-solves `ui_metrics` JS challenge

---

**Features**

| Command | Action |
|---------|--------|
| `twitter post <text>` | Create a tweet |
| `twitter thread <file>` | Post a thread |
| `twitter delete <id>` | Delete a tweet |
| `twitter like <id>` | Like a tweet |
| `twitter retweet <id>` | Retweet |
| `twitter quote <id> <text>` | Quote tweet |
| `twitter reply <id> <text>` | Reply to tweet |
| `twitter timeline` | Home timeline |
| `twitter notifications` | Your notifications |
| `twitter search <query>` | Search tweets |
| `twitter user <username>` | User profile |
| `twitter follow <username>` | Follow user |
| `twitter unfollow <username>` | Unfollow |
| `twitter followers` | Your followers |
| `twitter following` | Who you follow |
| `twitter bookmarks` | Saved tweets |
| `twitter drafts` | Draft tweets |
| `twitter schedule <text> <time>` | Schedule tweet |
| `twitter media <file>` | Upload image/video |
| `twitter poll <text> --choices A,B,C` | Create poll |
| `twitter dm <user> <message>` | Send DM |
| `twitter trends` | Trending topics |
| `twitter logout` | Clear session |

---

**Slash Commands in Cortex REPL**

```
/twitter post Hello from Cortex!
/twitter timeline
/twitter search "python" --latest
/twitter user codexbt
/twitter follow elonmusk
/twitter like 1234567890
/twitter retweet 1234567890
/twitter notifications
/twitter trends
/twitter bookmarks
/twitter dm elonmusk Hey!
```

---

**Config File**

`~/.cortex/twitter.json`:
```json
{
  "auth_token": "your_token_here",
  "client": "web",
  "endpoint": "web",
  "proxy": null,
  "transaction_ids": true
}
```

---

**Code Example**

```python
from cortex.twitter import TwitterClient

client = TwitterClient()
await client.login("your_auth_token")

# Post a tweet
tweet = await client.tweets.create("Hello from cmuskex! 🚀")
print(f"Posted: https://x.com/i/status/{tweet.id}")

# Like it
await client.tweets.like(tweet.id)

# Get user
user = await client.users.get_by_username("elonmusk")
print(f"{user.name} has {user.stats.followers.count} followers")

# Follow
await client.users.follow(user.id)

# Search
results = await client.search.tweets("AI agents")
for tweet in results.tweets[:10]:
    print(f"@{tweet.user.username}: {tweet.text}")
```

---

**Why cmuskex?**

- ✅ No official API limits
- ✅ No expensive API tiers
- ✅ Full feature access
- ✅ CLI-native workflow
- ✅ Scriptable & automatable
- ✅ Built on Cortex AI agent
- ✅ Works with Swarm 100 for mass ops

---

**Installation**

```bash
# Install Cortex
pip install -e .

# Login to Twitter
cortex twitter login --token YOUR_AUTH_TOKEN

# Start posting
cortex twitter post "Built with cmuskex 🚀"
```

---

**Getting your Auth Token**

1. Open x.com in browser
2. Press F12 → Developer Tools
3. Application → Cookies → x.com
4. Find `auth_token` cookie
5. Copy its value

---

**Advanced Features**

- **Client emulation**: `android`, `iphone`, `web`, `tweetdeck`
- **Proxy support**: HTTP, SOCKS4, SOCKS5
- **Rate limit handling**: Auto-retry with backoff
- **Multi-account**: Switch between accounts
- **Batch operations**: Mass follow/unfollow/like via Swarm 100

---

**Built with ❤️ by Cortex Team**

Not affiliated with X Corp.

#Cortex #cmuskex #Twitter #CLI #OpenSource #Python #AI