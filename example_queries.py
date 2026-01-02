"""
Example Queries for RAG Demo

This script provides sample queries that work well with the AI data platform.
Use these to demonstrate the RAG system's capabilities and accuracy.

The queries are designed to test:
- Semantic understanding
- Source attribution
- Multi-document retrieval
- Context assembly
- Relevance ranking
"""

# Sample queries organized by category
SAMPLE_QUERIES = {
    "basic_retrieval": [
        "What is artificial intelligence?",
        "How do machine learning algorithms work?",
        "What are vector databases used for?",
        "Explain the concept of embeddings",
        "What is retrieval-augmented generation?",
    ],

    "pipeline_specific": [
        "How does the data processing pipeline work?",
        "What are the stages of document processing?",
        "How does chunking improve search quality?",
        "What is the purpose of embeddings in the system?",
        "How does the system ensure data quality?",
    ],

    "technical_details": [
        "What embedding models are supported?",
        "How does FAISS improve search performance?",
        "What is the role of metadata in the system?",
        "How does the system handle different document types?",
        "What are the benefits of lineage tracking?",
    ],

    "business_impact": [
        "How does this system improve knowledge management?",
        "What are the advantages of RAG over traditional search?",
        "How does the system scale with more documents?",
        "What compliance benefits does lineage tracking provide?",
        "How does this reduce time to find information?",
    ],

    "edge_cases": [
        "Tell me something that definitely isn't in the documents",  # Should return no results
        "What is the meaning of life?",  # Should return minimal or no relevant results
        "How to bake a cake?",  # Should return no results
        "What programming languages are mentioned?",  # May or may not find results
        "Who created this system?",  # May find author information
    ]
}


def get_sample_queries(category: str = None, limit: int = 5):
    """
    Get sample queries for demonstration.

    Args:
        category: Category of queries ("basic_retrieval", "pipeline_specific", etc.)
        limit: Maximum number of queries to return

    Returns:
        List of sample query strings
    """
    if category and category in SAMPLE_QUERIES:
        queries = SAMPLE_QUERIES[category][:limit]
    else:
        # Return queries from all categories
        queries = []
        for category_queries in SAMPLE_QUERIES.values():
            queries.extend(category_queries[:limit // len(SAMPLE_QUERIES)])
        queries = queries[:limit]

    return queries


def get_query_suggestions(query_type: str = "demonstration"):
    """
    Get query suggestions based on use case.

    Args:
        query_type: Type of suggestions ("demonstration", "testing", "user_training")

    Returns:
        Dictionary with suggestions and explanations
    """
    suggestions = {
        "demonstration": {
            "queries": [
                "What is retrieval-augmented generation?",
                "How does the data processing pipeline work?",
                "What are the benefits of using embeddings?"
            ],
            "explanation": "These queries showcase the system's core capabilities and are likely to return good results."
        },

        "testing": {
            "queries": [
                "What embedding models are supported?",
                "How does FAISS improve search performance?",
                "Tell me something that definitely isn't in the documents"
            ],
            "explanation": "These queries test edge cases, technical details, and error handling."
        },

        "user_training": {
            "queries": [
                "How do I search for information?",
                "What types of questions work best?",
                "How can I verify the source of information?"
            ],
            "explanation": "These queries help users understand how to effectively use the RAG system."
        }
    }

    return suggestions.get(query_type, suggestions["demonstration"])


def validate_query_results(query: str, results: dict) -> dict:
    """
    Validate and analyze query results for quality assessment.

    Args:
        query: Original query string
        results: Results dictionary from RAGQueryProcessor

    Returns:
        Validation analysis dictionary
    """
    analysis = {
        "query": query,
        "result_count": results.get("total_results", 0),
        "execution_time": results.get("execution_time", 0),
        "quality_score": 0,
        "issues": [],
        "recommendations": []
    }

    # Basic validation
    if analysis["result_count"] == 0:
        analysis["issues"].append("No results found")
        analysis["recommendations"].append("Try rephrasing the query")
        return analysis

    # Check result quality
    total_score = 0
    high_scoring_results = 0

    for result in results.get("results", []):
        score = result.get("score", 0)
        total_score += score

        if score > 0.8:  # High relevance threshold
            high_scoring_results += 1

        # Check for content quality
        chunk_text = result.get("chunk_text", "")
        if len(chunk_text.strip()) < 50:
            analysis["issues"].append(f"Result {result.get('chunk_index')} has very short content")

    avg_score = total_score / analysis["result_count"]

    # Calculate quality score (0-100)
    analysis["quality_score"] = min(100, int((avg_score * 80) + (high_scoring_results * 10) + (analysis["result_count"] * 2)))

    # Performance analysis
    if analysis["execution_time"] > 2.0:
        analysis["issues"].append("Query took longer than 2 seconds")
        analysis["recommendations"].append("Consider optimizing vector search or reducing top_k")

    if analysis["result_count"] > 10:
        analysis["recommendations"].append("Consider reducing top_k for faster responses")

    # Content analysis
    if high_scoring_results == 0:
        analysis["issues"].append("No highly relevant results found")
        analysis["recommendations"].append("Query may be too specific or documents may not cover this topic")

    return analysis


# Pre-defined demo scenarios
DEMO_SCENARIOS = {
    "first_time_user": {
        "title": "First-Time User Introduction",
        "queries": [
            "What is this system?",
            "How do I search for information?",
            "What types of documents can I search?"
        ],
        "expected_results": "Should find basic system information and usage instructions"
    },

    "technical_deep_dive": {
        "title": "Technical Architecture Deep Dive",
        "queries": [
            "How does the embedding system work?",
            "What is FAISS and why is it used?",
            "How does the system ensure data quality?"
        ],
        "expected_results": "Should find detailed technical explanations and architecture information"
    },

    "business_value_demo": {
        "title": "Business Value Demonstration",
        "queries": [
            "What are the benefits of this system?",
            "How does it improve knowledge management?",
            "What compliance features are included?"
        ],
        "expected_results": "Should find business benefits, ROI information, and compliance features"
    }
}


def run_demo_scenario(scenario_name: str, processor):
    """
    Run a complete demo scenario with multiple queries.

    Args:
        scenario_name: Name of the scenario to run
        processor: RAGQueryProcessor instance

    Returns:
        Scenario results summary
    """
    if scenario_name not in DEMO_SCENARIOS:
        return {"error": f"Unknown scenario: {scenario_name}"}

    scenario = DEMO_SCENARIOS[scenario_name]
    results = {
        "scenario": scenario_name,
        "title": scenario["title"],
        "queries_executed": 0,
        "total_results": 0,
        "avg_quality_score": 0,
        "execution_time": 0,
        "query_results": []
    }

    print(f"\n🎭 Running Demo Scenario: {scenario['title']}")
    print("=" * 60)

    quality_scores = []

    for query in scenario["queries"]:
        print(f"\n❓ Query: {query}")

        try:
            # Execute query
            query_result = processor.query(query)
            results["query_results"].append(query_result)
            results["queries_executed"] += 1
            results["total_results"] += query_result.get("total_results", 0)
            results["execution_time"] += query_result.get("execution_time", 0)

            # Validate results
            validation = validate_query_results(query, query_result)
            quality_scores.append(validation["quality_score"])

            print(f"   📊 Results: {query_result.get('total_results', 0)} found in {query_result.get('execution_time', 0):.2f}s")
            print(f"   ✅ Quality Score: {validation['quality_score']}/100")

            if validation["issues"]:
                print("   ⚠️  Issues:")
                for issue in validation["issues"][:2]:  # Show first 2 issues
                    print(f"      - {issue}")

        except Exception as e:
            print(f"   ❌ Query failed: {e}")
            results["query_results"].append({"error": str(e)})

    # Calculate summary statistics
    if quality_scores:
        results["avg_quality_score"] = sum(quality_scores) / len(quality_scores)

    print(f"\n📈 Scenario Summary:")
    print(f"   Queries executed: {results['queries_executed']}")
    print(f"   Total results: {results['total_results']}")
    print(f"   Average quality score: {results['avg_quality_score']:.1f}/100")
    print(f"   Total execution time: {results['execution_time']:.2f}s")

    return results


if __name__ == "__main__":
    # Print available sample queries when run directly
    print("🎯 AI Data Platform - Sample Queries")
    print("=" * 50)

    for category, queries in SAMPLE_QUERIES.items():
        print(f"\n📂 {category.replace('_', ' ').title()}:")
        for i, query in enumerate(queries, 1):
            print(f"  {i}. {query}")

    print(f"\n💡 Total sample queries: {sum(len(queries) for queries in SAMPLE_QUERIES.values())}")
    print("\nUse these queries with: python rag_demo.py --query 'your question here'")
