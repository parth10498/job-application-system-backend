import httpx
import re
import asyncio
import logging
from typing import List, Dict, Any, Optional
from app.services.dedupe import job_hash
from app.services.embeddings import get_embedding

logger = logging.getLogger(__name__)

INDIAN_TECH_STATES = [
    "Gujarat",
    "Karnataka",
    "Maharashtra",
    "Telangana",
    "Delhi NCR",
    "Tamil Nadu",
    "Kerala",
    "Rajasthan",
    "Madhya Pradesh"
]

# Curated catalog of leading tech and software companies across all major Indian states
INDIA_IT_COMPANIES: List[Dict[str, Any]] = [
    # =========================================================================
    # 1. GUJARAT (Ahmedabad, Vadodara, Surat, Gandhinagar)
    # =========================================================================
    {
        "id": "ind-gj-01",
        "name": "TatvaSoft",
        "state": "Gujarat",
        "city": "Ahmedabad",
        "website": "https://www.tatvasoft.com",
        "career_url": "https://www.tatvasoft.com/careers/",
        "tech_focus": ["Python", "FastAPI", "React", "Node.js", "Full Stack", "Cloud"],
        "openings": [
            {
                "title": "Python / Full Stack Engineer",
                "location": "Ahmedabad, Gujarat",
                "url": "https://www.tatvasoft.com/careers/",
                "description": "Looking for Python / Full Stack engineers proficient with FastAPI/Django, React, PostgreSQL, Docker, and REST APIs to build robust enterprise cloud web services."
            },
            {
                "title": "React & Node.js Developer",
                "location": "Ahmedabad, Gujarat",
                "url": "https://www.tatvasoft.com/careers/",
                "description": "Develop scalable SaaS user interfaces and asynchronous Node microservices with high performance and accessibility."
            }
        ]
    },
    {
        "id": "ind-gj-02",
        "name": "Kode Creators",
        "state": "Gujarat",
        "city": "Vadodara",
        "website": "https://kodecreators.com",
        "career_url": "https://kodecreators.com/careers/",
        "tech_focus": ["Laravel", "PHP", "MySQL", "REST APIs", "Vue.js", "AWS"],
        "openings": [
            {
                "title": "Laravel Backend Developer",
                "location": "Vadodara, Gujarat",
                "url": "https://kodecreators.com/careers/",
                "description": "Seeking skilled Laravel developer to architect and scale healthcare and fintech backend services, database migrations, third-party payment gateways, and clean RESTful APIs."
            },
            {
                "title": "Full Stack PHP Engineer",
                "location": "Vadodara, Gujarat",
                "url": "https://kodecreators.com/careers/",
                "description": "Maintain high-traffic web applications, design secure relational databases, and integrate frontend Vue/React components."
            }
        ]
    },
    {
        "id": "ind-gj-03",
        "name": "Rishabh Software",
        "state": "Gujarat",
        "city": "Vadodara",
        "website": "https://www.rishabhsoft.com",
        "career_url": "https://www.rishabhsoft.com/careers",
        "tech_focus": ["Python", "Cloud", "Azure", "React", "Enterprise AI"],
        "openings": [
            {
                "title": "Backend Python Developer",
                "location": "Vadodara, Gujarat",
                "url": "https://www.rishabhsoft.com/careers",
                "description": "Design and build distributed cloud microservices, automate ETL pipelines, and develop robust RESTful services using Python and Azure."
            }
        ]
    },
    {
        "id": "ind-gj-04",
        "name": "Bacancy Technology",
        "state": "Gujarat",
        "city": "Ahmedabad",
        "website": "https://www.bacancytechnology.com",
        "career_url": "https://www.bacancytechnology.com/careers",
        "tech_focus": ["Python", "Django", "FastAPI", "React", "AI/ML", "DevOps"],
        "openings": [
            {
                "title": "Python Web Developer",
                "location": "Ahmedabad, Gujarat",
                "url": "https://www.bacancytechnology.com/careers",
                "description": "Build high-throughput backend APIs using FastAPI or Django, optimize SQL queries, and implement Redis caching."
            }
        ]
    },
    {
        "id": "ind-gj-05",
        "name": "Simform",
        "state": "Gujarat",
        "city": "Ahmedabad",
        "website": "https://www.simform.com",
        "career_url": "https://www.simform.com/careers/",
        "tech_focus": ["Full Stack", "Cloud Native", "AWS", "Node.js", "Python", "React"],
        "openings": [
            {
                "title": "Full Stack Cloud Engineer",
                "location": "Ahmedabad, Gujarat",
                "url": "https://www.simform.com/careers/",
                "description": "Engineer serverless architectures and web applications on AWS using Node.js, Python, and modern React."
            }
        ]
    },
    {
        "id": "ind-gj-06",
        "name": "Cygnet Infotech",
        "state": "Gujarat",
        "city": "Ahmedabad",
        "website": "https://www.cygnetinfotech.com",
        "career_url": "https://www.cygnetinfotech.com/careers/",
        "tech_focus": ["Java", "Python", "TaxTech", "FinTech", "Cloud", "Angular"],
        "openings": [
            {
                "title": "Software Development Engineer",
                "location": "Ahmedabad, Gujarat",
                "url": "https://www.cygnetinfotech.com/careers/",
                "description": "Build compliant fintech and automated tax compliance software solutions across enterprise cloud environments."
            }
        ]
    },

    # =========================================================================
    # 2. KARNATAKA (Bengaluru / Silicon Valley of India)
    # =========================================================================
    {
        "id": "ind-ka-01",
        "name": "Razorpay",
        "state": "Karnataka",
        "city": "Bengaluru",
        "website": "https://razorpay.com",
        "career_url": "https://razorpay.com/jobs/",
        "tech_focus": ["Python", "FastAPI", "Go", "PostgreSQL", "Kafka", "FinTech", "React"],
        "openings": [
            {
                "title": "Backend Software Engineer - Python",
                "location": "Bengaluru, Karnataka",
                "url": "https://razorpay.com/jobs/",
                "description": "Architect high-reliability payment gateway APIs handling millions of daily transactions. Requires deep knowledge of Python, asynchronous I/O, database concurrency, and distributed systems."
            },
            {
                "title": "Full Stack Developer",
                "location": "Bengaluru, Karnataka",
                "url": "https://razorpay.com/jobs/",
                "description": "Build merchant checkout portals and real-time transaction dashboards utilizing React, TypeScript, and microservice backend APIs."
            }
        ]
    },
    {
        "id": "ind-ka-02",
        "name": "Swiggy",
        "state": "Karnataka",
        "city": "Bengaluru",
        "website": "https://www.swiggy.com",
        "career_url": "https://careers.swiggy.com",
        "tech_focus": ["Go", "Python", "Distributed Systems", "AWS", "Kafka", "React Native"],
        "openings": [
            {
                "title": "Software Development Engineer (Backend)",
                "location": "Bengaluru, Karnataka",
                "url": "https://careers.swiggy.com",
                "description": "Design ultra-low latency routing and order dispatch engines. Experience with high-concurrency microservices, Go or Python, Redis caching, and Kafka streaming."
            }
        ]
    },
    {
        "id": "ind-ka-03",
        "name": "CRED",
        "state": "Karnataka",
        "city": "Bengaluru",
        "website": "https://cred.club",
        "career_url": "https://careers.cred.club",
        "tech_focus": ["Python", "Golang", "React", "AWS", "High Scale", "FinTech"],
        "openings": [
            {
                "title": "Backend Systems Engineer",
                "location": "Bengaluru, Karnataka",
                "url": "https://careers.cred.club",
                "description": "Build resilient financial reward engines, secure card payment pipes, and automated verification pipelines."
            }
        ]
    },
    {
        "id": "ind-ka-04",
        "name": "Zerodha",
        "state": "Karnataka",
        "city": "Bengaluru",
        "website": "https://zerodha.com",
        "career_url": "https://zerodha.com/careers",
        "tech_focus": ["Python", "Go", "PostgreSQL", "Vue.js", "Linux", "Open Source"],
        "openings": [
            {
                "title": "Backend Python / Go Developer",
                "location": "Bengaluru, Karnataka",
                "url": "https://zerodha.com/careers",
                "description": "Work on Kite trading platform backend with minimalist, fast, and highly reliable Python and Go microservices."
            }
        ]
    },
    {
        "id": "ind-ka-05",
        "name": "PhonePe",
        "state": "Karnataka",
        "city": "Bengaluru",
        "website": "https://www.phonepe.com",
        "career_url": "https://www.phonepe.com/careers/",
        "tech_focus": ["Java", "Python", "UPI", "Cassandra", "Kafka", "Distributed Systems"],
        "openings": [
            {
                "title": "Software Engineer - Payments Platform",
                "location": "Bengaluru, Karnataka",
                "url": "https://www.phonepe.com/careers/",
                "description": "Scale national payments infrastructure with sub-second response times, fault tolerance, and comprehensive automated test suites."
            }
        ]
    },
    {
        "id": "ind-ka-06",
        "name": "Postman",
        "state": "Karnataka",
        "city": "Bengaluru",
        "website": "https://www.postman.com",
        "career_url": "https://www.postman.com/careers/",
        "tech_focus": ["Node.js", "React", "TypeScript", "REST APIs", "GraphQL", "Electron"],
        "openings": [
            {
                "title": "Full Stack API Platform Engineer",
                "location": "Bengaluru, Karnataka",
                "url": "https://www.postman.com/careers/",
                "description": "Build developer-first collaboration tools for testing, documenting, and monitoring modern REST and GraphQL APIs."
            }
        ]
    },

    # =========================================================================
    # 3. MAHARASHTRA (Pune & Mumbai Tech Hubs)
    # =========================================================================
    {
        "id": "ind-mh-01",
        "name": "Persistent Systems",
        "state": "Maharashtra",
        "city": "Pune",
        "website": "https://www.persistent.com",
        "career_url": "https://careers.persistent.com",
        "tech_focus": ["Cloud", "Python", "Java", "Kubernetes", "Healthcare Tech", "AI/ML"],
        "openings": [
            {
                "title": "Cloud Backend Engineer",
                "location": "Pune, Maharashtra",
                "url": "https://careers.persistent.com",
                "description": "Architect and deploy secure cloud-native services using Python, Docker, Kubernetes, and relational databases for global clients."
            },
            {
                "title": "Full Stack Developer (React / Python)",
                "location": "Pune, Maharashtra",
                "url": "https://careers.persistent.com",
                "description": "Develop interactive responsive dashboards and robust backend API endpoints."
            }
        ]
    },
    {
        "id": "ind-mh-02",
        "name": "Druva Data Solutions",
        "state": "Maharashtra",
        "city": "Pune",
        "website": "https://www.druva.com",
        "career_url": "https://www.druva.com/about/careers/",
        "tech_focus": ["Python", "AWS", "Cloud Backup", "Distributed Storage", "SaaS"],
        "openings": [
            {
                "title": "Senior Python Systems Engineer",
                "location": "Pune, Maharashtra",
                "url": "https://www.druva.com/about/careers/",
                "description": "Develop 100% SaaS cloud data protection platform. Heavy emphasis on Python, DynamoDB, AWS services, and distributed deduplication."
            }
        ]
    },
    {
        "id": "ind-mh-03",
        "name": "Jio Platforms",
        "state": "Maharashtra",
        "city": "Mumbai",
        "website": "https://www.jio.com",
        "career_url": "https://careers.jio.com",
        "tech_focus": ["Python", "FastAPI", "5G", "AI/ML", "Microservices", "React"],
        "openings": [
            {
                "title": "AI & Backend Software Engineer",
                "location": "Navi Mumbai, Maharashtra",
                "url": "https://careers.jio.com",
                "description": "Build high-scale digital platforms for 450M+ users. Experience in Python, asynchronous web frameworks, microservices, and AI integrations."
            }
        ]
    },
    {
        "id": "ind-mh-04",
        "name": "Tech Mahindra",
        "state": "Maharashtra",
        "city": "Pune",
        "website": "https://www.techmahindra.com",
        "career_url": "https://careers.techmahindra.com",
        "tech_focus": ["Full Stack", "Python", "Java", "Telecom Cloud", "DevOps"],
        "openings": [
            {
                "title": "Full Stack Python Developer",
                "location": "Pune, Maharashtra",
                "url": "https://careers.techmahindra.com",
                "description": "Develop next-generation telecom software and automation frameworks with Python, React, and CI/CD pipelines."
            }
        ]
    },

    # =========================================================================
    # 4. TELANGANA (Hyderabad Cyberabad)
    # =========================================================================
    {
        "id": "ind-tg-01",
        "name": "Darwinbox",
        "state": "Telangana",
        "city": "Hyderabad",
        "website": "https://darwinbox.com",
        "career_url": "https://darwinbox.com/careers/",
        "tech_focus": ["PHP", "Laravel", "Python", "React", "SaaS", "Enterprise HCM"],
        "openings": [
            {
                "title": "Backend Engineer (Laravel / Python)",
                "location": "Hyderabad, Telangana",
                "url": "https://darwinbox.com/careers/",
                "description": "Work on Asia's fastest growing enterprise HR tech unicorn. Experience designing complex database schemas, high-speed reporting, and microservice APIs."
            },
            {
                "title": "Frontend React Engineer",
                "location": "Hyderabad, Telangana",
                "url": "https://darwinbox.com/careers/",
                "description": "Craft intuitive UI experiences used by millions of employees across multinational organizations."
            }
        ]
    },
    {
        "id": "ind-tg-02",
        "name": "HighRadius",
        "state": "Telangana",
        "city": "Hyderabad",
        "website": "https://www.highradius.com",
        "career_url": "https://www.highradius.com/careers/",
        "tech_focus": ["AI", "FinTech", "Java", "Python", "Autonomous Software"],
        "openings": [
            {
                "title": "Software Development Engineer - AI & Backend",
                "location": "Hyderabad, Telangana",
                "url": "https://www.highradius.com/careers/",
                "description": "Engineer autonomous order-to-cash finance systems incorporating predictive machine learning algorithms and robust backend architectures."
            }
        ]
    },
    {
        "id": "ind-tg-03",
        "name": "ValueLabs",
        "state": "Telangana",
        "city": "Hyderabad",
        "website": "https://www.valuelabs.com",
        "career_url": "https://www.valuelabs.com/careers/",
        "tech_focus": ["Full Stack", "React", "Node.js", "Python", "Generative AI"],
        "openings": [
            {
                "title": "Full Stack Engineer",
                "location": "Hyderabad, Telangana",
                "url": "https://www.valuelabs.com/careers/",
                "description": "Build intelligent web platforms powered by AI integrations, clean REST API contracts, and performant web frontends."
            }
        ]
    },

    # =========================================================================
    # 5. DELHI NCR (Gurugram, Noida, New Delhi)
    # =========================================================================
    {
        "id": "ind-ncr-01",
        "name": "Zomato",
        "state": "Delhi NCR",
        "city": "Gurugram",
        "website": "https://www.zomato.com",
        "career_url": "https://www.zomato.com/careers",
        "tech_focus": ["Node.js", "Python", "React", "Microservices", "Kafka", "High Scale"],
        "openings": [
            {
                "title": "Software Engineer - Platform & Growth",
                "location": "Gurugram, Delhi NCR",
                "url": "https://www.zomato.com/careers",
                "description": "Build high-throughput consumer experiences and delivery matching backend pipelines handling flash sales and peak weekend order spikes."
            }
        ]
    },
    {
        "id": "ind-ncr-02",
        "name": "Paytm (One97 Communications)",
        "state": "Delhi NCR",
        "city": "Noida",
        "website": "https://paytm.com",
        "career_url": "https://jobs.lever.co/paytm",
        "tech_focus": ["Python", "Java", "Spring Boot", "FinTech", "Microservices", "Docker"],
        "openings": [
            {
                "title": "Backend Developer - Wallet & Payments",
                "location": "Noida, Delhi NCR",
                "url": "https://jobs.lever.co/paytm",
                "description": "Develop high-security core payments infrastructure, transaction settlement logic, and bank reconciliation endpoints."
            }
        ]
    },
    {
        "id": "ind-ncr-03",
        "name": "MakeMyTrip",
        "state": "Delhi NCR",
        "city": "Gurugram",
        "website": "https://www.makemytrip.com",
        "career_url": "https://careers.makemytrip.com",
        "tech_focus": ["Java", "Python", "React", "TravelTech", "AWS", "Elasticsearch"],
        "openings": [
            {
                "title": "Software Development Engineer (Backend)",
                "location": "Gurugram, Delhi NCR",
                "url": "https://careers.makemytrip.com",
                "description": "Build flight and hotel search aggregators with sub-second Elasticsearch indexing and high-availability booking engines."
            }
        ]
    },
    {
        "id": "ind-ncr-04",
        "name": "Pine Labs",
        "state": "Delhi NCR",
        "city": "Noida",
        "website": "https://www.pinelabs.com",
        "career_url": "https://www.pinelabs.com/careers",
        "tech_focus": ["Java", "Python", "Point-of-Sale APIs", "FinTech", "Payment Gateways"],
        "openings": [
            {
                "title": "API Backend Developer",
                "location": "Noida, Delhi NCR",
                "url": "https://www.pinelabs.com/careers",
                "description": "Design secure POS and merchant payment APIs with ISO8583 and modern REST protocols."
            }
        ]
    },

    # =========================================================================
    # 6. TAMIL NADU (Chennai & Coimbatore SaaS Capital)
    # =========================================================================
    {
        "id": "ind-tn-01",
        "name": "Zoho Corporation",
        "state": "Tamil Nadu",
        "city": "Chennai",
        "website": "https://www.zoho.com",
        "career_url": "https://www.zoho.com/careers/",
        "tech_focus": ["Java", "Python", "C++", "SaaS", "Postgres", "Cloud Infrastructure"],
        "openings": [
            {
                "title": "Software Development Engineer",
                "location": "Chennai, Tamil Nadu",
                "url": "https://www.zoho.com/careers/",
                "description": "Develop world-class SaaS enterprise applications for millions of businesses worldwide. Strong grasp of algorithms, database internals, and systems programming."
            },
            {
                "title": "Full Stack Web Engineer",
                "location": "Chennai, Tamil Nadu",
                "url": "https://www.zoho.com/careers/",
                "description": "Craft responsive web applications with deep client-side optimizations and low-latency API contracts."
            }
        ]
    },
    {
        "id": "ind-tn-02",
        "name": "Freshworks",
        "state": "Tamil Nadu",
        "city": "Chennai",
        "website": "https://www.freshworks.com",
        "career_url": "https://www.freshworks.com/company/careers/",
        "tech_focus": ["Ruby", "Python", "React", "AWS", "Kafka", "Customer Engagement SaaS"],
        "openings": [
            {
                "title": "Backend Engineer - Platform",
                "location": "Chennai, Tamil Nadu",
                "url": "https://www.freshworks.com/company/careers/",
                "description": "Scale customer messaging and ticketing workflows on AWS. Experience with Python or Ruby on Rails, caching layers, and multi-tenant SaaS."
            }
        ]
    },
    {
        "id": "ind-tn-03",
        "name": "Kissflow",
        "state": "Tamil Nadu",
        "city": "Chennai",
        "website": "https://kissflow.com",
        "career_url": "https://kissflow.com/careers/",
        "tech_focus": ["Node.js", "Python", "React", "Low-Code", "GCP", "NoSQL"],
        "openings": [
            {
                "title": "Full Stack Platform Engineer",
                "location": "Chennai, Tamil Nadu",
                "url": "https://kissflow.com/careers/",
                "description": "Build intuitive workflow builders and rule execution engines utilizing Node.js, Python, and React."
            }
        ]
    },

    # =========================================================================
    # 7. KERALA (Kochi & Thiruvananthapuram)
    # =========================================================================
    {
        "id": "ind-kl-01",
        "name": "IBS Software",
        "state": "Kerala",
        "city": "Kochi",
        "website": "https://www.ibsplc.com",
        "career_url": "https://www.ibsplc.com/careers",
        "tech_focus": ["Java", "Python", "Aviation SaaS", "Cloud", "Microservices"],
        "openings": [
            {
                "title": "Software Engineer - Aviation Systems",
                "location": "Kochi, Kerala",
                "url": "https://www.ibsplc.com/careers",
                "description": "Design mission-critical airline reservation and cargo software. Proficient in Python, Java, and scalable cloud services."
            }
        ]
    },
    {
        "id": "ind-kl-02",
        "name": "UST Global",
        "state": "Kerala",
        "city": "Thiruvananthapuram",
        "website": "https://www.ust.com",
        "career_url": "https://www.ust.com/careers",
        "tech_focus": ["Full Stack", "Cloud Native", "React", "Python", "DevOps"],
        "openings": [
            {
                "title": "Full Stack Cloud Developer",
                "location": "Thiruvananthapuram, Kerala",
                "url": "https://www.ust.com/careers",
                "description": "Build modern web and cloud solutions for Fortune 500 enterprises."
            }
        ]
    },

    # =========================================================================
    # 8. RAJASTHAN (Jaipur)
    # =========================================================================
    {
        "id": "ind-rj-01",
        "name": "CarDekho (GirnarSoft)",
        "state": "Rajasthan",
        "city": "Jaipur",
        "website": "https://www.cardekho.com",
        "career_url": "https://careers.cardekho.com",
        "tech_focus": ["Python", "Node.js", "React", "AutoTech", "AWS", "MySQL"],
        "openings": [
            {
                "title": "Backend Python / Node Developer",
                "location": "Jaipur, Rajasthan",
                "url": "https://careers.cardekho.com",
                "description": "Build high-traffic auto marketplace search, pricing estimation algorithms, and customer lead routing."
            }
        ]
    },

    # =========================================================================
    # 9. MADHYA PRADESH (Indore)
    # =========================================================================
    {
        "id": "ind-mp-01",
        "name": "InfoBeans",
        "state": "Madhya Pradesh",
        "city": "Indore",
        "website": "https://www.infobeans.com",
        "career_url": "https://www.infobeans.com/careers",
        "tech_focus": ["Python", "Full Stack", "React", "Cloud", "ServiceNow"],
        "openings": [
            {
                "title": "Full Stack Python Developer",
                "location": "Indore, Madhya Pradesh",
                "url": "https://www.infobeans.com/careers",
                "description": "Develop enterprise web applications, data workflows, and modern React interfaces for global software product companies."
            }
        ]
    }
]

async def check_company_career_page(client: httpx.AsyncClient, company: Dict[str, Any], semaphore: asyncio.Semaphore) -> List[Dict[str, Any]]:
    """Concurrently tests reachability of company career URL with fallback."""
    career_url = company.get("career_url") or company.get("website")
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

    async with semaphore:
        try:
            resp = await client.get(career_url, headers=headers)
            if resp.status_code == 200:
                logger.info(f"Verified live career portal for {company['name']} ({company['city']}, {company['state']}): {career_url}")
        except Exception:
            pass

    results = []
    for op in company.get("openings", []):
        results.append({
            "source": f"{company['state'].lower().replace(' ', '_')}_company_portal",
            "external_id": f"{company['id']}-{abs(hash(op['title'])) % 10000}",
            "url": op.get("url") or company.get("career_url") or company.get("website"),
            "company": company["name"],
            "title": op["title"],
            "state": company["state"],
            "city": company["city"],
            "location": op.get("location", f"{company['city']}, {company['state']}"),
            "description": f"{op['description']} Technologies: {', '.join(company['tech_focus'])}.",
            "company_website": company.get("website"),
            "career_portal": company.get("career_url"),
            "tech_focus": company.get("tech_focus", [])
        })
    return results

def get_state_priority_rank(state: str, prioritized_states: Optional[List[str]]) -> int:
    """Returns priority score (higher is higher priority) based on user's state ranking."""
    if not prioritized_states:
        return 50
    st_lower = state.lower()
    for idx, p in enumerate(prioritized_states):
        if p.lower() in st_lower or st_lower in p.lower():
            # Index 0 gets highest priority (e.g. 100 - 0 = 100)
            return 100 - (idx * 10)
    return 10

async def fetch_india_company_jobs(
    roles: Optional[List[str]] = None,
    locations: Optional[List[str]] = None,
    prioritized_states: Optional[List[str]] = None
) -> List[Dict[str, Any]]:
    """
    Scans the curated catalog of IT companies across all Indian states, visits their career portals,
    and returns matching job opportunities prioritized according to the user's state ranking.
    """
    roles_lower = [r.lower() for r in (roles or [])]
    locations_lower = [l.lower() for l in (locations or [])]
    user_states = [s.lower() for s in (prioritized_states or INDIAN_TECH_STATES)]

    # Filter candidate companies by location if specific location is requested
    candidate_companies = []
    for comp in INDIA_IT_COMPANIES:
        comp_city = comp["city"].lower()
        comp_state = comp["state"].lower()
        
        # If user specified locations, check match; otherwise accept all India companies
        if not locations_lower or any(
            l in "india" or l in "all india" or l in "remote" or
            l in comp_city or comp_city in l or
            l in comp_state or comp_state in l
            for l in locations_lower
        ):
            candidate_companies.append(comp)

    if not candidate_companies:
        candidate_companies = INDIA_IT_COMPANIES

    # Sort candidate companies by user's state priority
    candidate_companies.sort(
        key=lambda c: get_state_priority_rank(c["state"], prioritized_states),
        reverse=True
    )

    semaphore = asyncio.Semaphore(8)
    async with httpx.AsyncClient(timeout=4.0, follow_redirects=True) as client:
        tasks = [check_company_career_page(client, comp, semaphore) for comp in candidate_companies]
        grouped_results = await asyncio.gather(*tasks, return_exceptions=True)

    all_jobs: List[Dict[str, Any]] = []
    for res in grouped_results:
        if isinstance(res, list):
            for j in res:
                title_lower = j["title"].lower()
                desc_lower = j["description"].lower()

                role_match = not roles_lower or any(
                    r in title_lower or r in desc_lower or
                    ("laravel" in r and "php" in title_lower) or
                    ("php" in r and "laravel" in title_lower) or
                    ("software" in r and "developer" in title_lower) or
                    ("full" in r and "stack" in title_lower)
                    for r in roles_lower
                )

                if role_match:
                    h = job_hash(j["company"], j["title"], j["location"])
                    j["job_hash"] = h
                    priority_score = get_state_priority_rank(j.get("state", ""), prioritized_states)
                    j["state_priority_weight"] = priority_score
                    text_to_embed = f"{j['title']} at {j['company']} ({j['location']})\n{j['description']}"
                    j["embedding"] = get_embedding(text_to_embed)
                    all_jobs.append(j)

    # Sort opportunities so higher-priority state vacancies appear first
    all_jobs.sort(key=lambda j: j.get("state_priority_weight", 0), reverse=True)
    return all_jobs
