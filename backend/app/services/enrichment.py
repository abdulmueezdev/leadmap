import httpx
from urllib.parse import urlparse, urljoin
import re
from typing import Dict, Any

class EnrichmentService:
    def __init__(self):
        self.timeout = httpx.Timeout(10.0)
        self.user_agent = "LeadMapBot/1.0 (+http://example.com/bot)"

    async def _check_robots(self, client: httpx.AsyncClient, url: str) -> bool:
        """Check if we are allowed to scrape this URL by reading robots.txt"""
        parsed = urlparse(url)
        robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
        try:
            resp = await client.get(robots_url)
            if resp.status_code == 200:
                # Basic check: if it disallows all, respect it.
                # A full robots.txt parser like `urllib.robotparser` is synchronous.
                # For Phase 2, we just check for Disallow: /
                text = resp.text.lower()
                if "user-agent: *" in text and "disallow: /" in text:
                    return False
        except Exception:
            pass
        return True

    def _extract_signals(self, html: str, url: str) -> Dict[str, Any]:
        """Extract signals like emails, social links, and tech stack from HTML"""
        html_lower = html.lower()
        
        # Tech stack detection
        has_wordpress = "wp-content" in html_lower or "wp-includes" in html_lower
        has_shopify = "cdn.shopify.com" in html_lower
        has_wix = "wix.com" in html_lower
        has_squarespace = "squarespace.com" in html_lower

        # Emails (basic regex)
        emails = list(set(re.findall(r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+', html)))
        
        # Social links
        social_links = []
        for platform in ["facebook.com", "instagram.com", "twitter.com", "linkedin.com"]:
            # Simple regex to find hrefs matching the platform
            links = re.findall(rf'href=["\'](https?://(?:www\.)?{platform}[^"\']*)["\']', html_lower)
            social_links.extend(links)
        
        return {
            "has_contact_form": "contact" in html_lower and "<form" in html_lower,
            "emails_found": list(set(emails)),
            "social_links": list(set(social_links)),
            "tech_stack": {
                "wordpress": has_wordpress,
                "shopify": has_shopify,
                "wix": has_wix,
                "squarespace": has_squarespace,
            }
        }

    async def enrich_url(self, url: str) -> Dict[str, Any]:
        from app.core.config import settings
        if not url or not url.startswith("http"):
            return {"error": "invalid_url"}
            
        if settings.MOCK_DATA_MODE:
            signals = {
                "has_contact_form": "complete" in url or "contact" in url,
                "emails_found": ["test@example.com"] if "complete" in url else [],
                "social_links": ["https://facebook.com/test"] if "complete" in url else [],
                "tech_stack": {
                    "wordpress": "complete" in url,
                    "shopify": False,
                    "wix": False,
                    "squarespace": False,
                }
            }
            return {
                "success": True,
                "signals": signals
            }

        try:
            async with httpx.AsyncClient(timeout=self.timeout, headers={"User-Agent": self.user_agent}) as client:
                allowed = await self._check_robots(client, url)
                if not allowed:
                    return {"error": "robots_txt_disallowed"}

                # HEAD request to check content type
                head_resp = await client.head(url, follow_redirects=True)
                content_type = head_resp.headers.get("Content-Type", "")
                if "text/html" not in content_type:
                    return {"error": f"unsupported_content_type_{content_type}"}

                # GET request
                resp = await client.get(url, follow_redirects=True)
                resp.raise_for_status()

                # Extract signals
                signals = self._extract_signals(resp.text, url)
                return {
                    "success": True,
                    "signals": signals
                }
        except httpx.RequestError as e:
            return {"error": "request_failed", "details": str(e)}
        except Exception as e:
            return {"error": "unknown_error", "details": str(e)}
