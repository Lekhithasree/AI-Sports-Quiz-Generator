from ddgs import DDGS


def get_live_news_context(sport_name):
    query = f"{sport_name} latest tournament results winners recent sports news"
    results_text = []

    try:
        with DDGS() as ddgs:
            results = ddgs.text(
                query,
                max_results=3
            )

            for index, result in enumerate(results, start=1):
                title = result.get("title", "No title")
                snippet = result.get("body", "No description available")
                url = result.get("href", "")

                results_text.append(
                    f"Source {index}\n"
                    f"Title: {title}\n"
                    f"Summary: {snippet}\n"
                    f"URL: {url}"
                )

    except Exception as error:
        return f"Live web search was unavailable: {error}"

    if not results_text:
        return "No recent web search results were found."

    return "\n\n".join(results_text)