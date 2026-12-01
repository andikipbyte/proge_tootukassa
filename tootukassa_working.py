import json
from urllib.request import Request, urlopen
URL = "https://www.tootukassa.ee/web/graphql"
QUERY = """
query jobOfferSearch($first: Int, $searchInput: InputToopakkumineAvalikOtsingDTO) {
  jobOffersQuery(first: $first, searchInput: $searchInput) {
    edges {
      nimetus
      asutusNimi
      brandNimi
      kinnitamineKp
    }
  }
}
"""
def search_jobs(keyword: str, count: int = 20) -> list[dict]:
    payload = {
        "query": QUERY,
        "variables": {
            "first": count,
            "searchInput": {"otsisona": keyword or None},
        },
    }
    request = Request(
        URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"},
    )
    with urlopen(request, timeout=30) as response:
        data = json.loads(response.read().decode("utf-8"))
    return data["data"]["jobOffersQuery"]["edges"]
def main():
    keyword = input("Sisesta märksõna (tühi = kõik): ").strip()
    jobs = search_jobs(keyword)
    if not jobs:
        print("Sobivaid tööpakkumisi ei leitud.")
        return
    for i, job in enumerate(jobs, start=1):
        title = job.get("nimetus")
        company = job.get("asutusNimi") or job.get("brandNimi") or "Märkimata"
        date = job.get("kinnitamineKp") or "Märkimata"
        print(f"{i}. {title} — {company} ({date})")
    print(f"\nKokku: {len(jobs)}")
if __name__ == "__main__":
    main()