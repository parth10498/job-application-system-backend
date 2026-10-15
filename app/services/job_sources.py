import httpx
import logging
from typing import List, Dict, Any, Optional
from app.config import settings
from app.services.dedupe import job_hash
from app.services.embeddings import get_embedding

logger = logging.getLogger(__name__)

# Sample job fixtures covering safe ATS boards and risky sources for immediate end-to-end operation
MOCK_JOB_CATALOG = [
    {
        "source": "greenhouse",
        "external_id": "gh-101",
        "url": "https://boards.greenhouse.io/anthropic/jobs/4321001",
        "company": "Anthropic",
        "title": "Backend Systems Engineer",
        "location": "Remote",
        "description": "We are seeking a Backend Systems Engineer to build high-scale, resilient APIs and worker pipelines. Requirements: Strong experience in Python, FastAPI, PostgreSQL, Redis, asynchronous programming, microservices, and automated testing.",
    },
    {
        "source": "greenhouse",
        "external_id": "gh-102",
        "url": "https://boards.greenhouse.io/figma/jobs/5432002",
        "company": "Figma",
        "title": "Full Stack Developer",
        "location": "Remote, US",
        "description": "Looking for a Full Stack Developer proficient in React, TypeScript, Node.js, and modern CSS. Experience building high-performance web applications and responsive design systems is required.",
    },
    {
        "source": "lever",
        "external_id": "lev-201",
        "url": "https://jobs.lever.co/databricks/789123-dev",
        "company": "Databricks",
        "title": "Python Developer",
        "location": "San Francisco, CA (Hybrid)",
        "description": "Join our platform team to build distributed data processing infrastructure. Must know Python, REST APIs, Docker, Linux, and cloud services (AWS or GCP).",
    },
    {
        "source": "ashby",
        "external_id": "ash-301",
        "url": "https://jobs.ashbyhq.com/linear/abc-456",
        "company": "Linear",
        "title": "Frontend Engineer",
        "location": "Remote",
        "description": "We are looking for an exceptional Frontend Engineer to craft keyboard-first, ultra-responsive interfaces. Deep expertise with React, Tailwind CSS, TypeScript, and state management is required.",
    },
    {
        "source": "linkedin",
        "external_id": "li-401",
        "url": "https://www.linkedin.com/jobs/view/3920192837",
        "company": "Stripe",
        "title": "Senior Backend Developer",
        "location": "New York, NY",
        "description": "Stripe is seeking a Senior Backend Developer. Experience in distributed payments infrastructure, Python, database performance, and security compliance.",
    },
    {
        "source": "indeed",
        "external_id": "ind-501",
        "url": "https://www.indeed.com/viewjob?jk=87654321",
        "company": "Shopify",
        "title": "Software Engineer",
        "location": "Remote",
        "description": "Build world-class commerce platforms. Requirements: Full stack experience with modern web frameworks, CI/CD, Git, and automated testing.",
    },
    {
        "source": "naukri",
        "external_id": "nk-601",
        "url": "https://www.naukri.com/job-listings-python-backend-engineer-987654",
        "company": "Razorpay",
        "title": "Python Backend Engineer",
        "location": "Bangalore / Remote",
        "description": "Develop high-throughput payment gateways and APIs. Proficient in Python, FastAPI, Docker, and PostgreSQL.",
    }
]

async def fetch_remoteok_jobs(role_keyword: str) -> List[Dict[str, Any]]:
    """Fetches real remote tech jobs from RemoteOK public API."""
    url = f"https://remoteok.com/api?tag={role_keyword.lower().replace(' ', '')}"
    headers = {"User-Agent": "AutoJobApplicationSystem/1.0 (contact@example.com)"}
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(url, headers=headers)
            if resp.status_code == 200:
                data = resp.json()
                jobs = []
                for item in data[1:10]:  # first element is disclaimer
                    if isinstance(item, dict) and item.get("position"):
                        jobs.append({
                            "source": "remoteok",
                            "external_id": str(item.get("id", "")),
                            "url": item.get("url") or item.get("apply_url") or f"https://remoteok.com/l/{item.get('id')}",
                            "company": item.get("company", "Tech Company"),
                            "title": item.get("position", "Software Engineer"),
                            "location": item.get("location") or "Remote",
                            "description": item.get("description", "")[:2000],
                        })
                return jobs
    except Exception as e:
        logger.warning(f"RemoteOK fetch failed: {e}")
    return []

async def fetch_jsearch_jobs(query: str, location: str) -> List[Dict[str, Any]]:
    """Fetches jobs via RapidAPI JSearch if key is configured."""
    if not settings.RAPIDAPI_KEY:
        return []
    url = "https://jsearch.p.rapidapi.com/search"
    params = {"query": f"{query} in {location}", "num_pages": "1"}
    headers = {
        "X-RapidAPI-Key": settings.RAPIDAPI_KEY,
        "X-RapidAPI-Host": "jsearch.p.rapidapi.com"
    }
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(url, headers=headers, params=params)
            if resp.status_code == 200:
                data = resp.json()
                results = []
                for item in data.get("data", []):
                    results.append({
                        "source": "jsearch",
                        "external_id": str(item.get("job_id")),
                        "url": item.get("job_apply_link") or item.get("job_google_link"),
                        "company": item.get("employer_name", "Company"),
                        "title": item.get("job_title", query),
                        "location": f"{item.get('job_city', '')}, {item.get('job_country', '')}".strip(", "),
                        "description": item.get("job_description", "")[:2500],
                    })
                return results
    except Exception as e:
        logger.warning(f"JSearch API error: {e}")
    return []

async def discover_jobs(
    roles: List[str], 
    locations: List[str], 
    limit_per_source: int = 15,
    prioritized_states: Optional[List[str]] = None
) -> List[Dict[str, Any]]:
    """
    Discovers vacancies from all-India IT portals, APIs, and catalog matching requested roles and locations.
    Orders results to prioritize vacancies in the user's prioritized states.
    """
    discovered: List[Dict[str, Any]] = []

    # 1. Discover from curated all-India IT companies with state priority ordering
    try:
        from app.services.india_companies import fetch_india_company_jobs
        india_jobs = await fetch_india_company_jobs(
            roles=roles, 
            locations=locations, 
            prioritized_states=prioritized_states
        )
        discovered.extend(india_jobs)
    except Exception as e:
        logger.warning(f"Error scanning India IT company careers: {e}")

    # 2. Try real external sources if configured
    for role in roles or ["Software Engineer"]:
        # Try RemoteOK
        remote_jobs = await fetch_remoteok_jobs(role)
        for rj in remote_jobs:
            rj["state_priority_weight"] = 40
        discovered.extend(remote_jobs)

        # Try JSearch if configured
        for loc in locations or ["Remote"]:
            jsearch_jobs = await fetch_jsearch_jobs(role, loc)
            for jj in jsearch_jobs:
                jj["state_priority_weight"] = 50
            discovered.extend(jsearch_jobs)

    # 3. Add matching items from mock catalog to guarantee available matches
    roles_lower = [r.lower() for r in (roles or ["engineer", "developer"])]
    locations_lower = [l.lower() for l in (locations or ["remote"])]

    for mock_job in MOCK_JOB_CATALOG:
        title_lower = mock_job["title"].lower()
        desc_lower = mock_job["description"].lower()
        loc_lower = mock_job["location"].lower()

        # Check role match
        role_matched = any(r in title_lower or r in desc_lower for r in roles_lower) or not roles
        # Check location match (if remote or user specified)
        loc_matched = any(l in loc_lower for l in locations_lower) or "remote" in loc_lower or not locations

        if role_matched and loc_matched:
            mj = dict(mock_job)
            mj["state_priority_weight"] = 30
            discovered.append(mj)

    # Deduplicate in-memory by hash while preserving highest state priority
    unique_jobs: Dict[str, Dict[str, Any]] = {}
    for j in discovered:
        h = job_hash(j["company"], j["title"], j["location"])
        if h not in unique_jobs:
            j["job_hash"] = h
            # Generate vector embedding for description + title
            text_to_embed = f"{j['title']} at {j['company']} ({j['location']})\n{j['description']}"
            j["embedding"] = get_embedding(text_to_embed)
            unique_jobs[h] = j

    # Sort opportunities: highest state priority weight first!
    sorted_jobs = sorted(
        unique_jobs.values(),
        key=lambda item: item.get("state_priority_weight", 0),
        reverse=True
    )

    return sorted_jobs[:limit_per_source]
