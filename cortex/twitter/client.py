import asyncio
import random
import time
from typing import Optional, List, Dict, Any
from cortex.twitter.config import TwitterConfig, AutomationConfig, AUTOMATIONS_DIR


class TwitterClient:
    """Wrapper around emusks-style Twitter API for Cortex."""

    def __init__(self, config: Optional[TwitterConfig] = None):
        self.config = config or TwitterConfig()
        self._client = None
        self._logged_in = False

    async def login(self, auth_token: Optional[str] = None) -> bool:
        """Login to Twitter using emusks."""
        try:
            from emusks import Emusks

            self._client = Emusks()
            params = self.config.to_login_params()
            if auth_token:
                params["auth_token"] = auth_token
                self.config.auth_token = auth_token
                self.config.save()

            await self._client.login(params)
            self._logged_in = True
            return True
        except ImportError:
            raise RuntimeError("emusks not installed. Run: pip install emusks")
        except Exception as e:
            raise RuntimeError(f"Twitter login failed: {str(e)}")

    def _ensure_logged_in(self):
        if not self._logged_in:
            raise RuntimeError("Not logged in. Run: cortex twitter login")

    async def post(self, text: str, **kwargs) -> Dict[str, Any]:
        """Create a tweet."""
        self._ensure_logged_in()
        tweet = await self._client.tweets.create(text, **kwargs)
        return self._parse_tweet(tweet)

    async def delete(self, tweet_id: str) -> bool:
        """Delete a tweet."""
        self._ensure_logged_in()
        await self._client.tweets.delete(tweet_id)
        return True

    async def like(self, tweet_id: str) -> bool:
        """Like a tweet."""
        self._ensure_logged_in()
        await self._client.tweets.like(tweet_id)
        return True

    async def unlike(self, tweet_id: str) -> bool:
        """Unlike a tweet."""
        self._ensure_logged_in()
        await self._client.tweets.unlike(tweet_id)
        return True

    async def retweet(self, tweet_id: str) -> bool:
        """Retweet a tweet."""
        self._ensure_logged_in()
        await self._client.tweets.retweet(tweet_id)
        return True

    async def unretweet(self, tweet_id: str) -> bool:
        """Undo retweet."""
        self._ensure_logged_in()
        await self._client.tweets.unretweet(tweet_id)
        return True

    async def reply(self, tweet_id: str, text: str) -> Dict[str, Any]:
        """Reply to a tweet."""
        self._ensure_logged_in()
        tweet = await self._client.tweets.create(text, replyTo=tweet_id)
        return self._parse_tweet(tweet)

    async def quote(self, tweet_id: str, text: str) -> Dict[str, Any]:
        """Quote tweet."""
        self._ensure_logged_in()
        tweet = await self._client.tweets.create(text, quoteTweetId=tweet_id)
        return self._parse_tweet(tweet)

    async def timeline(self, count: int = 20) -> List[Dict[str, Any]]:
        """Get home timeline."""
        self._ensure_logged_in()
        result = await self._client.timelines.home(count=count)
        return [self._parse_tweet(t) for t in result.get("tweets", [])]

    async def notifications(self, count: int = 20) -> List[Dict[str, Any]]:
        """Get notifications."""
        self._ensure_logged_in()
        result = await self._client.account.notifications(count=count)
        return [self._parse_notification(n) for n in result.get("notifications", [])]

    async def search(self, query: str, count: int = 20, mode: str = "top") -> List[Dict[str, Any]]:
        """Search tweets."""
        self._ensure_logged_in()
        if mode == "latest":
            result = await self._client.search.latest(query, count=count)
        elif mode == "media":
            result = await self._client.search.media(query, count=count)
        else:
            result = await self._client.search.tweets(query, count=count)
        return [self._parse_tweet(t) for t in result.get("tweets", [])]

    async def user(self, username: str) -> Optional[Dict[str, Any]]:
        """Get user by username."""
        self._ensure_logged_in()
        user = await self._client.users.getByUsername(username)
        return self._parse_user(user)

    async def follow(self, user_id: str) -> bool:
        """Follow a user."""
        self._ensure_logged_in()
        await self._client.users.follow(user_id)
        return True

    async def unfollow(self, user_id: str) -> bool:
        """Unfollow a user."""
        self._ensure_logged_in()
        await self._client.users.unfollow(user_id)
        return True

    async def get_followers(self, count: int = 20) -> List[Dict[str, Any]]:
        """Get your followers."""
        self._ensure_logged_in()
        me = await self._client.account.viewer()
        result = await self._client.users.followers(me.id, count=count)
        return [self._parse_user(u) for u in result.get("users", [])]

    async def get_following(self, count: int = 20) -> List[Dict[str, Any]]:
        """Get who you follow."""
        self._ensure_logged_in()
        me = await self._client.account.viewer()
        result = await self._client.users.following(me.id, count=count)
        return [self._parse_user(u) for u in result.get("users", [])]

    async def bookmarks(self, count: int = 20) -> List[Dict[str, Any]]:
        """Get bookmarks."""
        self._ensure_logged_in()
        result = await self._client.account.bookmarks(count=count)
        return [self._parse_tweet(t) for t in result.get("tweets", [])]

    async def trends(self) -> List[Dict[str, Any]]:
        """Get trending topics."""
        self._ensure_logged_in()
        result = await self._client.discovery.trends()
        return result.get("trends", [])

    async def dm(self, user_id: str, text: str) -> bool:
        """Send DM."""
        self._ensure_logged_in()
        await self._client.messages.send(user_id, text)
        return True

    async def upload_media(self, filepath: str, alt_text: str = "") -> str:
        """Upload media and return media_id."""
        self._ensure_logged_in()
        result = await self._client.media.create(filepath, alt_text=alt_text)
        return result.media_id

    def _parse_tweet(self, tweet) -> Dict[str, Any]:
        return {
            "id": tweet.id,
            "text": tweet.text,
            "created_at": tweet.created_at,
            "username": tweet.user.username if hasattr(tweet, 'user') else None,
            "name": tweet.user.name if hasattr(tweet, 'user') else None,
            "stats": {
                "likes": tweet.stats.likes if hasattr(tweet, 'stats') else 0,
                "retweets": tweet.stats.retweets if hasattr(tweet, 'stats') else 0,
                "replies": tweet.stats.replies if hasattr(tweet, 'stats') else 0,
                "views": tweet.stats.views if hasattr(tweet, 'stats') else 0,
            },
            "url": f"https://x.com/i/status/{tweet.id}",
        }

    def _parse_user(self, user) -> Dict[str, Any]:
        return {
            "id": user.id,
            "username": user.username,
            "name": user.name,
            "description": user.description,
            "followers": user.stats.followers.count if hasattr(user, 'stats') else 0,
            "following": user.stats.following if hasattr(user, 'stats') else 0,
            "verified": user.verification.verified if hasattr(user, 'verification') else False,
        }

    def _parse_notification(self, notif) -> Dict[str, Any]:
        return {
            "type": notif.type,
            "text": notif.text,
            "created_at": notif.created_at,
            "from_user": notif.user.username if hasattr(notif, 'user') else None,
        }


class AutomationRunner:
    """Runs Twitter automations."""

    def __init__(self):
        self._running = False
        self._tasks: List[asyncio.Task] = []
        self._client: Optional[TwitterClient] = None

    async def start(self, automation: AutomationConfig) -> str:
        """Start an automation."""
        self._client = TwitterClient()
        if not self._client.config.is_authenticated:
            raise RuntimeError("Twitter not configured. Run: cortex twitter login")
        await self._client.login()

        self._running = True
        task = asyncio.create_task(self._run_automation(automation))
        self._tasks.append(task)
        return automation.id

    async def stop(self, automation_id: str) -> bool:
        """Stop an automation."""
        self._running = False
        for task in self._tasks:
            task.cancel()
        self._tasks.clear()
        return True

    async def _run_automation(self, automation: AutomationConfig):
        """Execute automation based on type."""
        while self._running and automation.enabled:
            try:
                params = automation.params
                atype = automation.automation_type

                if atype == "post":
                    await self._run_post_automation(params)
                elif atype == "like":
                    await self._run_like_automation(params)
                elif atype == "follow":
                    await self._run_follow_automation(params)
                elif atype == "retweet":
                    await self._run_retweet_automation(params)
                elif atype == "search_auto":
                    await self._run_search_automation(params)
                else:
                    automation.errors.append(f"Unknown automation type: {atype}")

                automation.run_count += 1
                automation.last_run = datetime.now().isoformat()
                automation.save()

            except Exception as e:
                automation.errors.append(str(e))
                automation.save()

            # Wait for next run
            interval = automation.params.get("interval_minutes", 60) * 60
            await asyncio.sleep(interval)

    async def _run_post_automation(self, params: Dict[str, Any]):
        """Auto-post tweets."""
        tweets = params.get("tweets", [])
        if not tweets:
            return
        text = random.choice(tweets)
        await self._client.post(text)

    async def _run_like_automation(self, params: Dict[str, Any]):
        """Auto-like tweets matching search."""
        query = params.get("query", "")
        count = params.get("count", 5)
        tweets = await self._client.search(query, count=count)
        for tweet in tweets:
            await self._client.like(tweet["id"])
            await asyncio.sleep(random.uniform(2, 5))

    async def _run_follow_automation(self, params: Dict[str, Any]):
        """Auto-follow users."""
        query = params.get("query", "")
        count = params.get("count", 5)
        results = await self._client.search(query, count=count)
        # Get unique users from tweets
        users_followed = set()
        for tweet in results:
            uid = tweet.get("username")
            if uid and uid not in users_followed:
                user = await self._client.user(uid)
                if user:
                    await self._client.follow(user["id"])
                    users_followed.add(uid)
                    await asyncio.sleep(random.uniform(3, 8))

    async def _run_retweet_automation(self, params: Dict[str, Any]):
        """Auto-retweet matching tweets."""
        query = params.get("query", "")
        min_faves = params.get("min_faves", 10)
        count = params.get("count", 3)
        tweets = await self._client.search(f"{query} min_faves:{min_faves}", count=count)
        for tweet in tweets:
            await self._client.retweet(tweet["id"])
            await asyncio.sleep(random.uniform(3, 7))

    async def _run_search_automation(self, params: Dict[str, Any]):
        """Complex search-based automation (like + follow + retweet)."""
        query = params.get("query", "")
        actions = params.get("actions", ["like"])
        count = params.get("count", 5)
        tweets = await self._client.search(query, count=count)
        for tweet in tweets:
            if "like" in actions:
                await self._client.like(tweet["id"])
            if "retweet" in actions:
                await self._client.retweet(tweet["id"])
            if "follow" in actions:
                user = await self._client.user(tweet.get("username", ""))
                if user:
                    await self._client.follow(user["id"])
            await asyncio.sleep(random.uniform(2, 6))