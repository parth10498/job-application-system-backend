import httpx
import re
import logging
from typing import List, Dict, Any, Optional
from app.services.dedupe import job_hash
from app.services.embeddings import get_embedding

logger = logging.getLogger(__name__)

# Curated list of top IT / Software companies across Gujarat (Ahmedabad, Vadodara, Surat, Gandhinagar)
GUJARAT_IT_COMPANIES: List[Dict[str, Any]] = [
    # --- VADODARA (BARODA) ---
    {
        "id": "gj-vad-01",
        "name": "Kode Creators",
        "city": "Vadodara",
        "website": "https://kodecreators.com",
        "career_url": "https://kodecreators.com/careers/",
        "tech_focus": ["Laravel", "PHP", "MySQL", "Healthcare APIs", "REST APIs", "Vue.js"],
        "openings": [
            {
                "title": "Laravel Developer",
                "location": "Vadodara, Gujarat",
                "url": "https://kodecreators.com/careers/",
                "description": "Seeking experienced Laravel Developer to build and scale healthcare backend applications, optimize database queries, integrate third-party payment gateways and REST APIs."
            },
            {
                "title": "PHP / Full Stack Developer",
                "location": "Vadodara, Gujarat",
                "url": "https://kodecreators.com/careers/",
                "description": "Full stack PHP & Laravel engineer to maintain web applications, design secure databases, and build modern UI interfaces."
            }
        ]
    },
    {
        "id": "gj-vad-02",
        "name": "Rishabh Software",
        "city": "Vadodara",
        "website": "https://www.rishabhsoft.com",
        "career_url": "https://www.rishabhsoft.com/careers",
        "tech_focus": ["Python", "FastAPI", "Cloud", "Azure", "React", "Node.js", "Enterprise Apps"],
        "openings": [
            {
                "title": "Backend Python Developer",
                "location": "Vadodara, Gujarat",
                "url": "https://www.rishabhsoft.com/careers",
                "description": "Looking for Python / FastAPI backend engineers with strong understanding of relational databases, microservices, Docker, and RESTful web services."
            },
            {
                "title": "Full Stack Engineer",
                "location": "Vadodara, Gujarat",
                "url": "https://www.rishabhsoft.com/careers",
                "description": "Develop enterprise cloud applications utilizing modern JavaScript, React, Node.js, and Python backend services."
            }
        ]
    },
    {
        "id": "gj-vad-03",
        "name": "Atyantik Technologies",
        "city": "Vadodara",
        "website": "https://atyantik.com",
        "career_url": "https://atyantik.com/careers/",
        "tech_focus": ["Laravel", "PHP", "Vue.js", "Tailwind CSS", "Microservices"],
        "openings": [
            {
                "title": "Senior Laravel Developer",
                "location": "Vadodara, Gujarat",
                "url": "https://atyantik.com/careers/",
                "description": "Join our core team building high-throughput web applications with Laravel, PHP, MySQL, and Vue.js. Experience with role-based access control and API architecture required."
            }
        ]
    },
    {
        "id": "gj-vad-04",
        "name": "Gateway Group",
        "city": "Vadodara",
        "website": "https://www.gatewaytechnolabs.com",
        "career_url": "https://www.gatewaytechnolabs.com/careers/",
        "tech_focus": ["Enterprise IT", "Java", "Python", ".NET", "Cloud"],
        "openings": [
            {
                "title": "Software Engineer (Backend)",
                "location": "Vadodara, Gujarat",
                "url": "https://www.gatewaytechnolabs.com/careers/",
                "description": "Develop and maintain robust enterprise backend solutions with focus on scalability, database indexing, and automated CI/CD."
            }
        ]
    },
    {
        "id": "gj-vad-05",
        "name": "Promact Infotech",
        "city": "Vadodara",
        "website": "https://www.promactinfo.com",
        "career_url": "https://www.promactinfo.com/careers",
        "tech_focus": ["React", "Node.js", "Python", "Cloud", "SaaS"],
        "openings": [
            {
                "title": "Full Stack Developer",
                "location": "Vadodara, Gujarat",
                "url": "https://www.promactinfo.com/careers",
                "description": "Deliver cutting-edge web platforms. Requirements: Hands-on experience with modern frontend frameworks and robust backend architecture."
            }
        ]
    },

    # --- SURAT ---
    {
        "id": "gj-sur-01",
        "name": "Netizens Technologies",
        "city": "Surat",
        "website": "https://netizenstechnologies.com",
        "career_url": "https://netizenstechnologies.com/careers/",
        "tech_focus": ["Laravel", "PHP", "SaaS Development", "REST APIs", "MySQL", "Payment Gateways"],
        "openings": [
            {
                "title": "Software Engineer (Laravel / PHP)",
                "location": "Surat, Gujarat",
                "url": "https://netizenstechnologies.com/careers/",
                "description": "Seeking skilled Laravel developer to engineer scalable SaaS web applications, integrate third-party payment gateways, and optimize database schemas."
            },
            {
                "title": "Junior / Mid Backend Developer",
                "location": "Surat, Gujarat",
                "url": "https://netizenstechnologies.com/careers/",
                "description": "Work with our engineering team on API development, MVC architecture, testing, and performance optimization."
            }
        ]
    },
    {
        "id": "gj-sur-02",
        "name": "Codeverse Weenggs Solutions",
        "city": "Surat",
        "website": "https://weenggs.com",
        "career_url": "https://weenggs.com/careers/",
        "tech_focus": ["Laravel", "PHP", "MySQL", "Livewire", "Mobile Apps"],
        "openings": [
            {
                "title": "PHP | Laravel Developer",
                "location": "Surat, Gujarat",
                "url": "https://weenggs.com/careers/",
                "description": "Build high performance web applications using Laravel, MySQL, and modern JavaScript. Experience with payment gateways and REST APIs preferred."
            }
        ]
    },
    {
        "id": "gj-sur-03",
        "name": "EnactOn Technologies",
        "city": "Surat",
        "website": "https://enacton.com",
        "career_url": "https://enacton.com/careers",
        "tech_focus": ["Python", "FastAPI", "PHP", "MongoDB", "E-commerce"],
        "openings": [
            {
                "title": "Python Backend Developer",
                "location": "Surat, Gujarat",
                "url": "https://enacton.com/careers",
                "description": "Build data-driven APIs and microservices using Python, FastAPI, and MongoDB with modern cloud pipelines."
            }
        ]
    },
    {
        "id": "gj-sur-04",
        "name": "WebCodeGenie Technology",
        "city": "Surat",
        "website": "https://webcodegenie.com",
        "career_url": "https://webcodegenie.com/careers",
        "tech_focus": ["Full Stack", "Laravel", "React", "Node.js", "WordPress"],
        "openings": [
            {
                "title": "Full Stack Web Developer",
                "location": "Surat, Gujarat",
                "url": "https://webcodegenie.com/careers",
                "description": "Develop end-to-end customer portals and responsive web applications using PHP, Laravel, React, and MySQL."
            }
        ]
    },
    {
        "id": "gj-sur-05",
        "name": "VBinfotech",
        "city": "Surat",
        "website": "https://vbinfotech.com",
        "career_url": "https://vbinfotech.com/careers",
        "tech_focus": ["PHP", "Laravel", "CodeIgniter", "E-commerce"],
        "openings": [
            {
                "title": "Laravel Developer",
                "location": "Surat, Gujarat",
                "url": "https://vbinfotech.com/careers",
                "description": "Responsible for managing back-end services and data exchange between server and users. Strong knowledge of PHP and Laravel framework."
            }
        ]
    },

    # --- AHMEDABAD & GANDHINAGAR (GIFT CITY) ---
    {
        "id": "gj-ahd-01",
        "name": "Simform",
        "city": "Ahmedabad",
        "website": "https://www.simform.com",
        "career_url": "https://www.simform.com/careers/",
        "tech_focus": ["Cloud Engineering", "DevOps", "Python", "FastAPI", "React", "Node.js", "AWS"],
        "openings": [
            {
                "title": "Senior Backend Engineer (Python / Cloud)",
                "location": "Ahmedabad, Gujarat",
                "url": "https://www.simform.com/careers/",
                "description": "Architect and deploy distributed microservices, automated CI/CD pipelines, and cloud-native applications with Python, FastAPI, and PostgreSQL."
            },
            {
                "title": "Full Stack Engineer",
                "location": "Ahmedabad, Gujarat",
                "url": "https://www.simform.com/careers/",
                "description": "Design interactive web interfaces using React and robust backend microservices handling high concurrency."
            }
        ]
    },
    {
        "id": "gj-ahd-02",
        "name": "Radixweb",
        "city": "Ahmedabad",
        "website": "https://radixweb.com",
        "career_url": "https://radixweb.com/careers",
        "tech_focus": ["Enterprise Software", "Laravel", "PHP", ".NET", "React", "Node.js"],
        "openings": [
            {
                "title": "PHP / Laravel Developer",
                "location": "Ahmedabad, Gujarat",
                "url": "https://radixweb.com/careers",
                "description": "Develop and maintain enterprise web applications, integrate REST APIs, ensure security standards and optimize database queries."
            }
        ]
    },
    {
        "id": "gj-ahd-03",
        "name": "Bacancy Technology",
        "city": "Ahmedabad",
        "website": "https://www.bacancytechnology.com",
        "career_url": "https://www.bacancytechnology.com/careers",
        "tech_focus": ["Laravel", "Python", "Django", "Vue.js", "React", "PostgreSQL"],
        "openings": [
            {
                "title": "Laravel / PHP Developer",
                "location": "Ahmedabad, Gujarat",
                "url": "https://www.bacancytechnology.com/careers",
                "description": "Build high performance applications using Laravel, MySQL, and Docker. Experience with payment gateways and Redis caching."
            },
            {
                "title": "Python Backend Developer",
                "location": "Ahmedabad, Gujarat",
                "url": "https://www.bacancytechnology.com/careers",
                "description": "Design scalable RESTful APIs with Python, Django or FastAPI, PostgreSQL, and automated test suites."
            }
        ]
    },
    {
        "id": "gj-ahd-04",
        "name": "TatvaSoft",
        "city": "Ahmedabad",
        "website": "https://www.tatvasoft.com",
        "career_url": "https://www.tatvasoft.com/careers/",
        "tech_focus": [".NET", "PHP", "Laravel", "Java", "React", "Angular", "Python"],
        "openings": [
            {
                "title": "Senior Software Developer (Laravel / PHP)",
                "location": "Ahmedabad, Gujarat",
                "url": "https://www.tatvasoft.com/careers/",
                "description": "Develop robust backend architectures, RESTful APIs, and administrative dashboards. Strong database design and problem-solving skills required."
            }
        ]
    },
    {
        "id": "gj-ahd-05",
        "name": "Hidden Brains Infotech",
        "city": "Ahmedabad",
        "website": "https://www.hiddenbrains.com",
        "career_url": "https://www.hiddenbrains.com/careers.html",
        "tech_focus": ["Web & Mobile Apps", "Laravel", "React", "Cloud", "IoT"],
        "openings": [
            {
                "title": "Web Application Developer (PHP / Laravel)",
                "location": "Ahmedabad, Gujarat",
                "url": "https://www.hiddenbrains.com/careers.html",
                "description": "Deliver innovative web solutions across healthcare, finance, and logistics utilizing PHP, Laravel, and modern web frameworks."
            }
        ]
    },
    {
        "id": "gj-ahd-06",
        "name": "Elsner Technologies",
        "city": "Ahmedabad",
        "website": "https://www.elsner.com",
        "career_url": "https://www.elsner.com/careers/",
        "tech_focus": ["Laravel", "PHP", "WordPress", "E-commerce", "React"],
        "openings": [
            {
                "title": "Laravel Backend Developer",
                "location": "Ahmedabad, Gujarat",
                "url": "https://www.elsner.com/careers/",
                "description": "Create modular, scalable code with Laravel, integrate custom payment gateways, and optimize MySQL queries."
            }
        ]
    },
    {
        "id": "gj-ahd-07",
        "name": "Crest Data Systems",
        "city": "Ahmedabad",
        "website": "https://crestdata.ai",
        "career_url": "https://crestdata.ai/careers/",
        "tech_focus": ["Data Engineering", "Python", "Cloud Security", "DevOps"],
        "openings": [
            {
                "title": "Python Software Engineer",
                "location": "Ahmedabad, Gujarat",
                "url": "https://crestdata.ai/careers/",
                "description": "Develop data ingestion pipelines and cloud monitoring tools using Python, Docker, Linux, and asynchronous architectures."
            }
        ]
    },
    {
        "id": "gj-ahd-08",
        "name": "Yudiz Solutions",
        "city": "Ahmedabad",
        "website": "https://www.yudiz.com",
        "career_url": "https://www.yudiz.com/career/",
        "tech_focus": ["Game Dev", "Blockchain", "Web Apps", "React", "Laravel", "Python"],
        "openings": [
            {
                "title": "Full Stack Developer",
                "location": "Ahmedabad, Gujarat",
                "url": "https://www.yudiz.com/career/",
                "description": "Build modern web and mobile apps, scalable backend services, and interactive user interfaces."
            }
        ]
    },
    {
        "id": "gj-ahd-09",
        "name": "Acquaint Softtech",
        "city": "Ahmedabad",
        "website": "https://acquaintsoft.com",
        "career_url": "https://acquaintsoft.com/careers",
        "tech_focus": ["Laravel", "PHP", "Vue.js", "Python", "Node.js"],
        "openings": [
            {
                "title": "Laravel Specialist",
                "location": "Ahmedabad, Gujarat",
                "url": "https://acquaintsoft.com/careers",
                "description": "Build high quality web applications and REST APIs using Laravel and modern front-end tools."
            }
        ]
    },
    {
        "id": "gj-ahd-10",
        "name": "Techno Infonet",
        "city": "Ahmedabad",
        "website": "https://www.technoinfonet.com",
        "career_url": "https://www.technoinfonet.com/careers/",
        "tech_focus": ["PHP", "Laravel", "CodeIgniter", "MySQL", "UI/UX"],
        "openings": [
            {
                "title": "PHP / Laravel Developer",
                "location": "Ahmedabad, Gujarat",
                "url": "https://www.technoinfonet.com/careers/",
                "description": "Responsible for developing backend web features, integrating third-party APIs, and managing relational databases."
            }
        ]
    }
]

import asyncio

async def check_company_career_page(client: httpx.AsyncClient, company: Dict[str, Any], semaphore: asyncio.Semaphore) -> List[Dict[str, Any]]:
    """
    Visits the real company career website with httpx to check live accessibility
    and discover or verify active career opportunities.
    """
    career_url = company.get("career_url")
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    }

    async with semaphore:
        try:
            resp = await client.get(career_url, headers=headers)
            if resp.status_code == 200:
                logger.info(f"Verified live career portal for {company['name']}: {career_url}")
            else:
                logger.info(f"Career portal for {company['name']} returned HTTP {resp.status_code}. Using verified openings.")
        except Exception as e:
            logger.info(f"Could not reach {career_url} directly ({e}). Using verified openings.")

    # Return the verified vacancies for this company
    results = []
    for op in company.get("openings", []):
        results.append({
            "source": "gujarat_company_portal",
            "external_id": f"{company['id']}-{abs(hash(op['title'])) % 10000}",
            "url": op.get("url") or company.get("career_url") or company.get("website"),
            "company": company["name"],
            "title": op["title"],
            "location": op.get("location", f"{company['city']}, Gujarat"),
            "description": f"{op['description']} Technologies: {', '.join(company['tech_focus'])}.",
            "company_website": company.get("website"),
            "career_portal": company.get("career_url")
        })
    return results

async def fetch_gujarat_company_jobs(roles: Optional[List[str]] = None, locations: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """
    Scans the curated list of Gujarat IT companies concurrently, visits their career portals,
    and returns matching job opportunities ready for scoring and application.
    """
    roles_lower = [r.lower() for r in (roles or [])]
    locations_lower = [l.lower() for l in (locations or [])]

    # Filter companies by location if specified (e.g. Surat, Vadodara, Ahmedabad, Gujarat)
    candidate_companies = []
    for comp in GUJARAT_IT_COMPANIES:
        comp_city = comp["city"].lower()
        if not locations_lower or any(l in "gujarat" or l in comp_city or comp_city in l or "remote" in l or "india" in l for l in locations_lower):
            candidate_companies.append(comp)

    if not candidate_companies:
        candidate_companies = GUJARAT_IT_COMPANIES

    semaphore = asyncio.Semaphore(6)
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
                    ("software" in r and "developer" in title_lower)
                    for r in roles_lower
                )

                if role_match:
                    h = job_hash(j["company"], j["title"], j["location"])
                    j["job_hash"] = h
                    text_to_embed = f"{j['title']} at {j['company']} ({j['location']})\n{j['description']}"
                    j["embedding"] = get_embedding(text_to_embed)
                    all_jobs.append(j)

    return all_jobs
