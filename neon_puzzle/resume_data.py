"""Structured resume data for Felipe Strefling.

Parsed from data/FelipeStrefling_Resume.pdf and stored as Python data
for fast lookup during checkpoint (d) Crew Manifest Transmissions.
"""

CREW_MEMBER = {
    "name": "Felipe Strefling",
    "title": "Senior Full-Stack / Platform Engineer",
    "location": "San Francisco, CA",
    "email": "felipe.strefling@gmail.com",
    "linkedin": "linkedin.com/in/phillipstrefling",
    "github": "github.com/circlenaut",
}

SUMMARY = (
    "Senior Full-Stack / Platform Engineer specializing in unstructured data "
    "pipelines, AI-enabled systems, and developer-facing platforms. Former "
    "founder with strong ownership across backend systems, integrations, and "
    "production delivery in fast-moving environments. Experienced in shipping "
    "reliable software that turns messy data into scalable, high-impact products."
)

EXPERIENCE = [
    {
        "company": "Lux 18",
        "description": "Luxury / Streetwear Retail",
        "role": "Senior Software Engineer / Platform Lead",
        "dates": "Aug 2024 – Present",
        "bullets": [
            "Designed and built unstructured data pipelines using FastAPI to ingest, normalize, and reconcile inventory, order, and document data across ERP APIs, Google Sheets, and relational databases.",
            "Implemented barcode-based inventory intake workflows and backend ingestion pipelines, alongside OCR and computer vision pipelines (OpenCV, Tesseract), to automate processing of shipping and inventory documents and eliminate manual data entry.",
            "Architected background task scheduling with locking, retries, and exponential backoff to support long-running, failure-prone workflows.",
            "Built automated inventory allocation and fulfillment logic, reducing processing time from days to hours while improving stock accuracy.",
            "Built document ingestion and tracking system for operational PDFs including shipping records, compliance documentation, and inventory tracking, with automated extraction, validation, and status notifications to support auditable material workflows.",
            "Impact: Enabled ~50% revenue growth ($10M to $15M), reduced operational labor costs by ~$140K/year, and prevented significant annual revenue loss from inventory discrepancies.",
        ],
        "tech": "Python, FastAPI, React, TypeScript, PostgreSQL, SQLAlchemy, OpenCV, Tesseract OCR, AWS S3, Docker",
    },
    {
        "company": "The New Face",
        "description": "Virtual Experiences Platform",
        "role": "Full-Stack Developer",
        "dates": "Aug 2023 – Nov 2023",
        "bullets": [
            "Built a developer-facing admin platform for an AWS pixel streaming system, providing real-time visibility into deployments, usage, and infrastructure costs.",
            "Implemented automated cost controls and spot instance orchestration, reducing baseline AWS spend by ~90% while maintaining performance and scalability.",
            "Engineered matchmaking and signaling services and resolved performance bottlenecks through instance-level I/O profiling.",
            "Delivered a production-ready platform in 4 months, enabling multiple enterprise client launches across US, EU, and APAC regions.",
        ],
        "tech": "Node.js, React, TypeScript, FastAPI, AWS EC2, Spot Instances, Route53",
    },
    {
        "company": "Proneer",
        "description": "Apparel Personalization SaaS",
        "role": "Senior ML Engineer / Data Scientist",
        "dates": "Jan 2020 – Oct 2021",
        "bullets": [
            "Designed and deployed a modular ML microservice architecture converting single images into accurate 3D human body models for apparel sizing recommendations.",
            "Integrated and productionized academic research (ProHMR, STRAPS) using PyTorch, achieving ~90% measurement accuracy within 2-6 cm of ground truth.",
            "Built a full computer vision pipeline (background removal, pose estimation, 3D reconstruction, measurement extraction) containerized for GPU infrastructure.",
            "Created large-scale data curation and labeling pipelines, scraping and tagging 60K+ apparel images and reducing manual labeling effort by ~95%.",
            "Enabled enterprise virtual fitting workflows and supported early commercialization of the platform.",
        ],
        "tech": "Python, PyTorch, FastAPI, Docker, GPU infrastructure, OpenPose, SMPL models",
    },
    {
        "company": "Chief Metaverse Officer Corp",
        "description": "Metaverse & Web3 Consultancy",
        "role": "Co-Founder & Senior Full-Stack Engineer",
        "dates": "Oct 2021 – May 2024",
        "bullets": [
            "Co-founded and led engineering for a consultancy delivering immersive, browser-based platforms for enterprise clients.",
            "Built 3D, pixel-streamed web platforms combining Unreal Engine with modern web applications.",
            "Delivered white-label client platforms used by multiple enterprise customers, contributing to ~$500K+ in total contract value.",
            "Designed secure onboarding using magic-link authentication and auto-provisioned wallets to reduce friction for non-technical users.",
            "Supported fundraising and client acquisition through technical demos, helping secure ~$120K in grant and angel funding.",
        ],
        "tech": "TypeScript, Next.js, Unreal Engine, Pixel Streaming, Solana, Metaplex",
    },
    {
        "company": "The Fashion DAO",
        "description": "Web3 Fashion Initiative",
        "role": "Technical Lead (Founding Team)",
        "dates": "Mar 2022 – May 2023",
        "bullets": [
            "Served as technical lead for The Fashion DAO, a flagship initiative under Chief Metaverse Officer Corp, supporting Web3 fashion activations, immersive experiences, and community-driven digital initiatives.",
        ],
        "tech": "",
    },
    {
        "company": "Queendom",
        "description": "Immersive Digital Marketplace",
        "role": "Technical Lead (Founding Team)",
        "dates": "Nov 2021 – Mar 2022",
        "bullets": [
            "Led engineering for Queendom, an immersive digital marketplace developed under Chief Metaverse Officer Corp using Unreal Engine pixel streaming, Solana/Metaplex, and a Next.js web frontend.",
        ],
        "tech": "",
    },
]

RESEARCH_EXPERIENCE = [
    {
        "company": "Boehringer Ingelheim",
        "description": "Pharmaceutical Manufacturing",
        "location": "Fremont, CA",
        "role": "Process Scientist II",
        "dates": "Sep 2017 – Feb 2019",
        "bullets": [
            "Contributed to development of continuous upstream processing platforms for antibody production in mammalian expression systems.",
            "Applied statistical analysis and data visualization (Spotfire) to experimental and production datasets.",
        ],
    },
    {
        "company": "Cibus Global",
        "description": "Agricultural Gene Editing",
        "location": "San Diego, CA",
        "role": "Senior Research Associate → Research Specialist",
        "dates": "Sep 2014 – Sep 2017",
        "bullets": [
            "Developed CRISPR/Cas9 flow cytometry assays and optimized experimental pipelines.",
            "Led and mentored a team of two senior research associates in product development studies.",
        ],
    },
]

SKILLS = {
    "languages": "Python, TypeScript, JavaScript",
    "backend": "FastAPI, SQLAlchemy, Node.js, Express, REST APIs, Background Processing",
    "frontend": "React, Next.js",
    "data_ai": "Unstructured Data, Data Pipelines, Computer Vision, OCR, Machine Learning",
    "cloud_infra": "AWS (EC2, S3, Spot Instances), Docker",
    "databases": "PostgreSQL, SQLite",
    "practices": "System design, API security, cost optimization, production debugging",
}

EDUCATION = {
    "degree": "Bachelor of Science (B.S.), Biotechnology",
    "school": "Worcester Polytechnic Institute",
    "honors": "Graduated with Distinction",
}


def get_full_resume_text() -> str:
    """Return the full resume as a single string for flexible lookups."""
    sections = []

    sections.append(f"{CREW_MEMBER['name']} - {CREW_MEMBER['title']}")
    sections.append(f"Location: {CREW_MEMBER['location']}")
    sections.append(f"\nSummary: {SUMMARY}")

    sections.append("\nExperience:")
    for job in EXPERIENCE:
        sections.append(f"\n{job['company']} — {job['description']}")
        sections.append(f"{job['role']} | {job['dates']}")
        for bullet in job["bullets"]:
            sections.append(f"  - {bullet}")
        if job["tech"]:
            sections.append(f"  Tech: {job['tech']}")

    sections.append("\nEarlier Scientific & Research Experience:")
    for job in RESEARCH_EXPERIENCE:
        sections.append(f"\n{job['company']} — {job['description']} | {job['location']}")
        sections.append(f"{job['role']} | {job['dates']}")
        for bullet in job["bullets"]:
            sections.append(f"  - {bullet}")

    sections.append("\nSkills:")
    for category, skills in SKILLS.items():
        sections.append(f"  {category}: {skills}")

    sections.append(f"\nEducation: {EDUCATION['degree']}")
    sections.append(f"  {EDUCATION['school']}")
    sections.append(f"  {EDUCATION['honors']}")

    return "\n".join(sections)
