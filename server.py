"""
Google SEO MCP Server
=====================
MCP server providing Google SEO tools:
- Search Console (search analytics, URL inspection, sitemaps)
- PageSpeed Insights
- Web Search Indexing API
- Knowledge Graph Search API
- Google Trends (via pytrends)
"""

import json
import os
import logging
from pathlib import Path
from datetime import datetime, timedelta

from mcp.server.fastmcp import FastMCP

# Google API imports
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
import requests

# Google Trends
from pytrends.request import TrendReq

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("google-seo-mcp")

SCOPES = [
    "https://www.googleapis.com/auth/webmasters.readonly",
    "https://www.googleapis.com/auth/webmasters",
    "https://www.googleapis.com/auth/indexing",
]

BASE_DIR = Path(__file__).parent
CLIENT_SECRETS = BASE_DIR / "client_secrets.json"
TOKEN_FILE = BASE_DIR / "token.json"

GOOGLE_API_KEY = os.environ.get("GOOGLE_API_KEY", "")

# ---------------------------------------------------------------------------
# MCP Server
# ---------------------------------------------------------------------------

mcp = FastMCP(
    "seo",
    description="Google SEO tools: Search Console, PageSpeed, Indexing, Knowledge Graph, Trends",
)

# ---------------------------------------------------------------------------
# Auth helpers
# ---------------------------------------------------------------------------


def get_oauth_credentials() -> Credentials:
    """Get or refresh OAuth2 credentials for Search Console / Indexing API."""
    creds = None

    if TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not CLIENT_SECRETS.exists():
                raise FileNotFoundError(
                    f"client_secrets.json not found at {CLIENT_SECRETS}. "
                    "Download OAuth credentials from Google Cloud Console."
                )
            flow = InstalledAppFlow.from_client_secrets_file(
                str(CLIENT_SECRETS), SCOPES
            )
            creds = flow.run_local_server(port=0)

        TOKEN_FILE.write_text(creds.to_json())

    return creds


def get_search_console_service():
    """Build Search Console API service."""
    creds = get_oauth_credentials()
    return build("searchconsole", "v1", credentials=creds)


def get_indexing_service():
    """Build Indexing API service."""
    creds = get_oauth_credentials()
    return build("indexing", "v3", credentials=creds)


# ---------------------------------------------------------------------------
# Tool: Search Console - Search Analytics
# ---------------------------------------------------------------------------


@mcp.tool()
def search_analytics(
    site_url: str,
    start_date: str = "",
    end_date: str = "",
    dimensions: str = "query",
    row_limit: int = 25,
    dimension_filter_expression: str = "",
) -> str:
    """
    Retrieve search analytics data from Google Search Console.

    Args:
        site_url: The site URL (e.g., "https://example.com" or "sc-domain:example.com")
        start_date: Start date in YYYY-MM-DD format (default: 28 days ago)
        end_date: End date in YYYY-MM-DD format (default: today)
        dimensions: Comma-separated dimensions: query, page, country, device, date, searchAppearance
        row_limit: Maximum number of rows to return (default: 25, max: 25000)
        dimension_filter_expression: Optional JSON filter expression
    """
    try:
        service = get_search_console_service()

        if not start_date:
            start_date = (datetime.now() - timedelta(days=28)).strftime("%Y-%m-%d")
        if not end_date:
            end_date = datetime.now().strftime("%Y-%m-%d")

        body = {
            "startDate": start_date,
            "endDate": end_date,
            "dimensions": [d.strip() for d in dimensions.split(",")],
            "rowLimit": min(row_limit, 25000),
        }

        if dimension_filter_expression:
            body["dimensionFilterGroups"] = json.loads(dimension_filter_expression)

        response = (
            service.searchanalytics()
            .query(siteUrl=site_url, body=body)
            .execute()
        )

        rows = response.get("rows", [])
        if not rows:
            return json.dumps({"message": "No data found for the given parameters."})

        results = []
        for row in rows:
            results.append(
                {
                    "keys": row.get("keys", []),
                    "clicks": row.get("clicks", 0),
                    "impressions": row.get("impressions", 0),
                    "ctr": round(row.get("ctr", 0) * 100, 2),
                    "position": round(row.get("position", 0), 1),
                }
            )

        return json.dumps(
            {
                "site_url": site_url,
                "start_date": start_date,
                "end_date": end_date,
                "dimensions": dimensions,
                "row_count": len(results),
                "rows": results,
            },
            ensure_ascii=False,
            indent=2,
        )

    except Exception as e:
        return json.dumps({"error": str(e)})


# ---------------------------------------------------------------------------
# Tool: Search Console - List Sites
# ---------------------------------------------------------------------------


@mcp.tool()
def list_sites() -> str:
    """List all sites registered in Google Search Console."""
    try:
        service = get_search_console_service()
        response = service.sites().list().execute()
        sites = response.get("siteEntry", [])
        return json.dumps(
            {
                "count": len(sites),
                "sites": [
                    {
                        "siteUrl": s.get("siteUrl"),
                        "permissionLevel": s.get("permissionLevel"),
                    }
                    for s in sites
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
    except Exception as e:
        return json.dumps({"error": str(e)})


# ---------------------------------------------------------------------------
# Tool: Search Console - Sitemaps
# ---------------------------------------------------------------------------


@mcp.tool()
def list_sitemaps(site_url: str) -> str:
    """
    List all sitemaps for a site in Google Search Console.

    Args:
        site_url: The site URL (e.g., "https://example.com" or "sc-domain:example.com")
    """
    try:
        service = get_search_console_service()
        response = service.sitemaps().list(siteUrl=site_url).execute()
        sitemaps = response.get("sitemap", [])
        return json.dumps(
            {
                "count": len(sitemaps),
                "sitemaps": [
                    {
                        "path": s.get("path"),
                        "lastSubmitted": s.get("lastSubmitted"),
                        "isPending": s.get("isPending"),
                        "isSitemapsIndex": s.get("isSitemapsIndex"),
                        "lastDownloaded": s.get("lastDownloaded"),
                        "warnings": s.get("warnings"),
                        "errors": s.get("errors"),
                    }
                    for s in sitemaps
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
    except Exception as e:
        return json.dumps({"error": str(e)})


# ---------------------------------------------------------------------------
# Tool: Search Console - URL Inspection
# ---------------------------------------------------------------------------


@mcp.tool()
def inspect_url(site_url: str, inspection_url: str) -> str:
    """
    Inspect a URL using Google Search Console URL Inspection API.

    Args:
        site_url: The site URL (e.g., "https://example.com" or "sc-domain:example.com")
        inspection_url: The full URL to inspect (e.g., "https://example.com/page")
    """
    try:
        service = get_search_console_service()
        body = {
            "inspectionUrl": inspection_url,
            "siteUrl": site_url,
        }
        response = service.urlInspection().index().inspect(body=body).execute()
        result = response.get("inspectionResult", {})

        index_status = result.get("indexStatusResult", {})
        mobile_usability = result.get("mobileUsabilityResult", {})
        rich_results = result.get("richResultsResult", {})

        return json.dumps(
            {
                "inspectionUrl": inspection_url,
                "indexStatus": {
                    "verdict": index_status.get("verdict"),
                    "coverageState": index_status.get("coverageState"),
                    "robotsTxtState": index_status.get("robotsTxtState"),
                    "indexingState": index_status.get("indexingState"),
                    "lastCrawlTime": index_status.get("lastCrawlTime"),
                    "pageFetchState": index_status.get("pageFetchState"),
                    "crawledAs": index_status.get("crawledAs"),
                },
                "mobileUsability": {
                    "verdict": mobile_usability.get("verdict"),
                    "issues": mobile_usability.get("issues", []),
                },
                "richResults": {
                    "verdict": rich_results.get("verdict"),
                    "detectedItems": rich_results.get("detectedItems", []),
                },
            },
            ensure_ascii=False,
            indent=2,
        )
    except Exception as e:
        return json.dumps({"error": str(e)})


# ---------------------------------------------------------------------------
# Tool: PageSpeed Insights
# ---------------------------------------------------------------------------


@mcp.tool()
def pagespeed_insights(
    url: str,
    strategy: str = "mobile",
    categories: str = "performance",
) -> str:
    """
    Analyze a page with Google PageSpeed Insights API.

    Args:
        url: The URL to analyze
        strategy: "mobile" or "desktop" (default: "mobile")
        categories: Comma-separated categories: performance, accessibility, best-practices, seo, pwa
    """
    try:
        api_url = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"
        params = {
            "url": url,
            "strategy": strategy.upper(),
        }

        for cat in categories.split(","):
            params.setdefault("category", [])
            if isinstance(params["category"], list):
                params["category"].append(cat.strip().upper())
            else:
                params["category"] = [params["category"], cat.strip().upper()]

        if GOOGLE_API_KEY:
            params["key"] = GOOGLE_API_KEY

        # Build URL manually for multi-value category param
        cat_list = params.pop("category", ["PERFORMANCE"])
        query_parts = [f"{k}={v}" for k, v in params.items()]
        for cat in cat_list:
            query_parts.append(f"category={cat}")
        full_url = f"{api_url}?{'&'.join(query_parts)}"

        response = requests.get(full_url, timeout=120)
        response.raise_for_status()
        data = response.json()

        lighthouse = data.get("lighthouseResult", {})
        categories_result = lighthouse.get("categories", {})
        audits = lighthouse.get("audits", {})

        # Extract category scores
        scores = {}
        for cat_key, cat_data in categories_result.items():
            scores[cat_key] = {
                "title": cat_data.get("title"),
                "score": round((cat_data.get("score") or 0) * 100),
            }

        # Extract Core Web Vitals
        core_web_vitals = {}
        cwv_keys = [
            "largest-contentful-paint",
            "cumulative-layout-shift",
            "total-blocking-time",
            "first-contentful-paint",
            "speed-index",
            "interactive",
        ]
        for key in cwv_keys:
            if key in audits:
                audit = audits[key]
                core_web_vitals[key] = {
                    "title": audit.get("title"),
                    "displayValue": audit.get("displayValue"),
                    "score": round((audit.get("score") or 0) * 100),
                }

        # Extract key opportunities
        opportunities = []
        for audit_key, audit_data in audits.items():
            if audit_data.get("details", {}).get("type") == "opportunity":
                if audit_data.get("score") is not None and audit_data["score"] < 1:
                    opportunities.append(
                        {
                            "title": audit_data.get("title"),
                            "description": audit_data.get("description"),
                            "displayValue": audit_data.get("displayValue"),
                            "score": round((audit_data.get("score") or 0) * 100),
                        }
                    )

        opportunities.sort(key=lambda x: x.get("score", 100))

        return json.dumps(
            {
                "url": url,
                "strategy": strategy,
                "scores": scores,
                "coreWebVitals": core_web_vitals,
                "opportunities": opportunities[:10],
            },
            ensure_ascii=False,
            indent=2,
        )

    except Exception as e:
        return json.dumps({"error": str(e)})


# ---------------------------------------------------------------------------
# Tool: Indexing API
# ---------------------------------------------------------------------------


@mcp.tool()
def request_indexing(url: str, action: str = "URL_UPDATED") -> str:
    """
    Request Google to index or remove a URL via the Indexing API.

    Args:
        url: The URL to submit for indexing
        action: "URL_UPDATED" (index/re-index) or "URL_DELETED" (remove from index)
    """
    try:
        service = get_indexing_service()
        body = {
            "url": url,
            "type": action,
        }
        response = service.urlNotifications().publish(body=body).execute()
        return json.dumps(
            {
                "url": url,
                "action": action,
                "urlNotificationMetadata": response.get("urlNotificationMetadata", {}),
            },
            ensure_ascii=False,
            indent=2,
        )
    except Exception as e:
        return json.dumps({"error": str(e)})


@mcp.tool()
def get_indexing_status(url: str) -> str:
    """
    Get the indexing notification status for a URL.

    Args:
        url: The URL to check
    """
    try:
        service = get_indexing_service()
        response = (
            service.urlNotifications()
            .getMetadata(url=url)
            .execute()
        )
        return json.dumps(response, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({"error": str(e)})


# ---------------------------------------------------------------------------
# Tool: Knowledge Graph Search
# ---------------------------------------------------------------------------


@mcp.tool()
def knowledge_graph_search(
    query: str,
    types: str = "",
    languages: str = "ja,en",
    limit: int = 10,
) -> str:
    """
    Search the Google Knowledge Graph.

    Args:
        query: Search query string
        types: Comma-separated entity types (e.g., "Person,Organization")
        languages: Comma-separated language codes (default: "ja,en")
        limit: Maximum results (default: 10)
    """
    try:
        if not GOOGLE_API_KEY:
            return json.dumps(
                {"error": "GOOGLE_API_KEY environment variable is not set."}
            )

        api_url = "https://kgsearch.googleapis.com/v1/entities:search"
        params = {
            "query": query,
            "key": GOOGLE_API_KEY,
            "limit": limit,
            "indent": True,
        }

        if types:
            params["types"] = types
        if languages:
            params["languages"] = languages

        response = requests.get(api_url, params=params, timeout=30)
        response.raise_for_status()
        data = response.json()

        results = []
        for item in data.get("itemListElement", []):
            entity = item.get("result", {})
            results.append(
                {
                    "name": entity.get("name"),
                    "type": entity.get("@type", []),
                    "description": entity.get("description"),
                    "detailedDescription": entity.get("detailedDescription", {}).get(
                        "articleBody"
                    ),
                    "url": entity.get("url"),
                    "resultScore": item.get("resultScore"),
                }
            )

        return json.dumps(
            {"query": query, "count": len(results), "results": results},
            ensure_ascii=False,
            indent=2,
        )

    except Exception as e:
        return json.dumps({"error": str(e)})


# ---------------------------------------------------------------------------
# Tool: Google Trends
# ---------------------------------------------------------------------------


@mcp.tool()
def google_trends(
    keywords: str,
    timeframe: str = "today 3-m",
    geo: str = "JP",
) -> str:
    """
    Get Google Trends data for keywords.

    Args:
        keywords: Comma-separated keywords (max 5)
        timeframe: Timeframe string (e.g., "today 3-m", "today 12-m", "2024-01-01 2024-12-31")
        geo: Country code (e.g., "JP", "US", default: "JP")
    """
    try:
        keyword_list = [k.strip() for k in keywords.split(",")][:5]

        pytrends = TrendReq(hl="ja-JP", tz=540)
        pytrends.build_payload(keyword_list, timeframe=timeframe, geo=geo)

        # Interest over time
        interest_df = pytrends.interest_over_time()
        interest_data = {}
        if not interest_df.empty:
            for kw in keyword_list:
                if kw in interest_df.columns:
                    interest_data[kw] = {
                        "average": round(interest_df[kw].mean(), 1),
                        "max": int(interest_df[kw].max()),
                        "min": int(interest_df[kw].min()),
                        "latest": int(interest_df[kw].iloc[-1]),
                        "trend": (
                            "up"
                            if interest_df[kw].iloc[-1] > interest_df[kw].iloc[0]
                            else "down"
                        ),
                    }

        # Related queries
        related = pytrends.related_queries()
        related_data = {}
        for kw in keyword_list:
            if kw in related:
                top = related[kw].get("top")
                rising = related[kw].get("rising")
                related_data[kw] = {
                    "top": (
                        top[["query", "value"]]
                        .head(10)
                        .to_dict(orient="records")
                        if top is not None and not top.empty
                        else []
                    ),
                    "rising": (
                        rising[["query", "value"]]
                        .head(10)
                        .to_dict(orient="records")
                        if rising is not None and not rising.empty
                        else []
                    ),
                }

        return json.dumps(
            {
                "keywords": keyword_list,
                "timeframe": timeframe,
                "geo": geo,
                "interest_over_time": interest_data,
                "related_queries": related_data,
            },
            ensure_ascii=False,
            indent=2,
        )

    except Exception as e:
        return json.dumps({"error": str(e)})


# ---------------------------------------------------------------------------
# Tool: Google Trends - Related Topics
# ---------------------------------------------------------------------------


@mcp.tool()
def google_trends_related_topics(
    keywords: str,
    timeframe: str = "today 3-m",
    geo: str = "JP",
) -> str:
    """
    Get related topics from Google Trends for given keywords.

    Args:
        keywords: Comma-separated keywords (max 5)
        timeframe: Timeframe string (e.g., "today 3-m", "today 12-m")
        geo: Country code (default: "JP")
    """
    try:
        keyword_list = [k.strip() for k in keywords.split(",")][:5]

        pytrends = TrendReq(hl="ja-JP", tz=540)
        pytrends.build_payload(keyword_list, timeframe=timeframe, geo=geo)

        related = pytrends.related_topics()
        result = {}
        for kw in keyword_list:
            if kw in related:
                top = related[kw].get("top")
                rising = related[kw].get("rising")
                result[kw] = {
                    "top": (
                        top[["topic_title", "topic_type", "value"]]
                        .head(10)
                        .to_dict(orient="records")
                        if top is not None and not top.empty
                        else []
                    ),
                    "rising": (
                        rising[["topic_title", "topic_type", "value"]]
                        .head(10)
                        .to_dict(orient="records")
                        if rising is not None and not rising.empty
                        else []
                    ),
                }

        return json.dumps(
            {
                "keywords": keyword_list,
                "timeframe": timeframe,
                "geo": geo,
                "related_topics": result,
            },
            ensure_ascii=False,
            indent=2,
        )

    except Exception as e:
        return json.dumps({"error": str(e)})


# ---------------------------------------------------------------------------
# Tool: Suggestions (autocomplete)
# ---------------------------------------------------------------------------


@mcp.tool()
def google_suggest(keyword: str, language: str = "ja") -> str:
    """
    Get Google search autocomplete suggestions for a keyword.

    Args:
        keyword: The keyword to get suggestions for
        language: Language code (default: "ja")
    """
    try:
        url = "https://suggestqueries.google.com/complete/search"
        params = {
            "client": "firefox",
            "q": keyword,
            "hl": language,
        }
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()

        suggestions = data[1] if len(data) > 1 else []

        return json.dumps(
            {
                "keyword": keyword,
                "language": language,
                "count": len(suggestions),
                "suggestions": suggestions,
            },
            ensure_ascii=False,
            indent=2,
        )

    except Exception as e:
        return json.dumps({"error": str(e)})


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    logger.info("Starting Google SEO MCP Server...")
    mcp.run()
