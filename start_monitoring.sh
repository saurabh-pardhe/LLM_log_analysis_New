#!/bin/bash
# Start RAG Evaluation Monitoring Stack

echo "=========================================="
echo "RAG Evaluation Monitoring Stack"
echo "=========================================="

# Check LLM configuration
USE_OLLAMA=${RAGAS_LLM_PROVIDER:-ollama}

if [ "$USE_OLLAMA" = "ollama" ]; then
    echo ""
    echo "✓ Using Ollama for RAGAS evaluation (no OpenAI key needed)"
    echo "  Model: ${RAGAS_LLM_MODEL:-mistral:7b}"
else
    # Check if OpenAI API key is set
    if [ -z "$OPENAI_API_KEY" ]; then
        echo ""
        echo "❌ ERROR: OPENAI_API_KEY not set"
        echo ""
        echo "Please set your OpenAI API key:"
        echo "  export OPENAI_API_KEY='sk-your-key-here'"
        echo ""
        echo "Or use Ollama instead (recommended):"
        echo "  export RAGAS_LLM_PROVIDER=ollama"
        echo ""
        echo "Then run this script again."
        exit 1
    fi
    echo ""
    echo "✓ Using OpenAI for RAGAS evaluation"
fi

# Start monitoring stack
echo ""
echo "Starting monitoring services..."
echo "  - Prometheus (metrics database)"
echo "  - Prometheus Pushgateway (metrics receiver)"
echo "  - Grafana (dashboards)"
echo "  - RAG Evaluation Service (scheduled evaluations)"
echo "  - Qdrant & ClickHouse (data stores)"
echo ""

docker compose -f docker-compose.services.yml --profile monitoring up -d

echo ""
echo "=========================================="
echo "✅ Monitoring Stack Started!"
echo "=========================================="
echo ""
echo "📊 Access Points:"
echo "  - Grafana Dashboard:  http://localhost:3000"
echo "  - Prometheus:         http://localhost:9090"
echo "  - Pushgateway:        http://localhost:9091"
echo ""
echo "📈 Default Dashboard:"
echo "  1. Open http://localhost:3000"
echo "  2. Go to Dashboards → Browse"
echo "  3. Open 'RAG Evaluation Dashboard'"
echo ""
echo "⏱️  Evaluation Schedule:"
echo "  - First run: Starting now (check logs)"
echo "  - Recurring: Every 6 hours"
echo ""
echo "🔍 View Logs:"
echo "  docker compose -f docker-compose.services.yml logs -f rag-evaluation"
echo ""
echo "🛑 Stop Monitoring:"
echo "  docker compose -f docker-compose.services.yml --profile monitoring down"
echo ""

