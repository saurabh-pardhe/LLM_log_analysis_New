.PHONY: help start services streamers evaluation monitoring stop logs clean test check-deps

# Color codes for output
GREEN  := \033[0;32m
YELLOW := \033[0;33m
BLUE   := \033[0;34m
RED    := \033[0;31m
NC     := \033[0m # No Color

# Default target
.DEFAULT_GOAL := help

##@ General

help: ## Display this help message
	@echo "$(BLUE)========================================$(NC)"
	@echo "$(BLUE)  MLOps RAG Evaluation - Makefile$(NC)"
	@echo "$(BLUE)========================================$(NC)"
	@echo ""
	@awk 'BEGIN {FS = ":.*##"; printf "Usage:\n  make $(YELLOW)<target>$(NC)\n\nTargets:\n"} /^[a-zA-Z_-]+:.*?##/ { printf "  $(YELLOW)%-20s$(NC) %s\n", $$1, $$2 } /^##@/ { printf "\n$(BLUE)%s$(NC)\n", substr($$0, 5) } ' $(MAKEFILE_LIST)

start: ## Interactive menu to start services, streamers, and evaluation
	@echo "$(BLUE)========================================$(NC)"
	@echo "$(BLUE)  Quick Start Menu$(NC)"
	@echo "$(BLUE)========================================$(NC)"
	@echo ""
	@echo "What would you like to start?"
	@echo ""
	@echo "  1) Core Services (Qdrant, ClickHouse, Prometheus, Grafana)"
	@echo "  2) All Services + Monitoring (includes RAGAS evaluation)"
	@echo "  3) Log Streamers (choose which datasets)"
	@echo "  4) Everything (Services + Streamers + Monitoring)"
	@echo "  5) Show Status of Running Services"
	@echo ""
	@read -p "Select option [1-5]: " choice; \
	case $$choice in \
		1) $(MAKE) --no-print-directory services ;; \
		2) $(MAKE) --no-print-directory services-full ;; \
		3) $(MAKE) --no-print-directory streamers-menu ;; \
		4) echo "$(BLUE)Starting everything...$(NC)"; \
		   $(MAKE) --no-print-directory services-full && \
		   sleep 3 && \
		   $(MAKE) --no-print-directory streamers-menu ;; \
		5) $(MAKE) --no-print-directory status ;; \
		*) echo "$(RED)Invalid option$(NC)" ;; \
	esac

##@ Setup & Dependencies

check-deps: ## Check if required dependencies are installed
	@echo "$(BLUE)Checking dependencies...$(NC)"
	@command -v docker >/dev/null 2>&1 || { echo "$(RED)✗ Docker not installed$(NC)"; exit 1; }
	@echo "$(GREEN)✓ Docker installed$(NC)"
	@docker compose version >/dev/null 2>&1 || { echo "$(RED)✗ Docker Compose not installed$(NC)"; exit 1; }
	@echo "$(GREEN)✓ Docker Compose installed$(NC)"
	@test -f venv/bin/activate && echo "$(GREEN)✓ Virtual environment found$(NC)" || echo "$(YELLOW)⚠ Virtual environment not found (run: python -m venv venv)$(NC)"

install: check-deps ## Install Python dependencies
	@echo "$(BLUE)Installing dependencies...$(NC)"
	@source venv/bin/activate && pip install -r src/evaluation/requirements.txt
	@echo "$(GREEN)✓ Dependencies installed$(NC)"

##@ Services

services: ## Start all core services (Qdrant, ClickHouse, Prometheus, Grafana)
	@echo "$(BLUE)Starting core services...$(NC)"
	@docker compose -f docker-compose.services.yml up -d qdrant clickhouse prometheus prometheus-pushgateway grafana
	@echo "$(GREEN)✓ Services started (Loki removed - using ClickHouse for all logs)$(NC)"

services-full: ## Start all services including OTEL, OpenWebUI, and API agents
	@echo "$(BLUE)Starting all services...$(NC)"
	@docker compose -f docker-compose.services.yml up -d qdrant clickhouse prometheus prometheus-pushgateway grafana otel-collector otel-log-sink openwebui api-agents
	@echo "$(GREEN)✓ All services started$(NC)"
	@echo ""
	@echo "$(YELLOW)Access points:$(NC)"
	@echo "  Grafana:    http://localhost:3000"
	@echo "  OpenWebUI:  http://localhost:3001"
	@echo "  Prometheus: http://localhost:9090"
	@echo "  Qdrant:     http://localhost:6333"
	@echo "  API Agents: http://localhost:8000"
	@echo ""
	@echo "$(YELLOW)Access points:$(NC)"
	@echo "  Grafana:    http://localhost:3000"
	@echo "  Prometheus: http://localhost:9090"
	@echo "  Qdrant:     http://localhost:6333"

services-full: ## Start all services including monitoring
	@echo "$(BLUE)Starting all services with monitoring...$(NC)"
	@docker compose -f docker-compose.services.yml --profile monitoring up -d
	@echo "$(GREEN)✓ All services started$(NC)"
	@$(MAKE) --no-print-directory status

services-stop: ## Stop all services
	@echo "$(BLUE)Stopping all services...$(NC)"
	@docker compose -f docker-compose.services.yml --profile monitoring down
	@echo "$(GREEN)✓ Services stopped$(NC)"

##@ Streamers (Log Ingestion)

streamers-menu: ## Interactive menu to select which streamers to run
	@echo "$(BLUE)========================================$(NC)"
	@echo "$(BLUE)  Select Log Streamers to Run$(NC)"
	@echo "$(BLUE)========================================$(NC)"
	@echo ""
	@echo "Available datasets:"
	@echo "  1) HDFS"
	@echo "  2) Spark"
	@echo "  3) Linux"
	@echo "  4) Apache"
	@echo "  5) Android"
	@echo "  6) Zookeeper"
	@echo "  7) All datasets"
	@echo "  8) Custom selection (comma-separated, e.g., 1,2,3)"
	@echo ""
	@read -p "Select option [1-8]: " choice; \
	case $$choice in \
		1) $(MAKE) --no-print-directory streamer-hdfs ;; \
		2) $(MAKE) --no-print-directory streamer-spark ;; \
		3) $(MAKE) --no-print-directory streamer-linux ;; \
		4) $(MAKE) --no-print-directory streamer-apache ;; \
		5) $(MAKE) --no-print-directory streamer-android ;; \
		6) $(MAKE) --no-print-directory streamer-zookeeper ;; \
		7) $(MAKE) --no-print-directory streamers-all ;; \
		8) $(MAKE) --no-print-directory streamers-custom ;; \
		*) echo "$(RED)Invalid option$(NC)" ;; \
	esac

streamer-hdfs: ## Run HDFS log streamer only
	@echo "$(BLUE)Starting HDFS log streamer...$(NC)"
	@docker compose -f docker-compose.streamers.yml up -d streamer-hdfs
	@echo "$(GREEN)✓ HDFS streamer started$(NC)"

streamer-spark: ## Run Spark log streamer only
	@echo "$(BLUE)Starting Spark log streamer...$(NC)"
	@docker compose -f docker-compose.streamers.yml up -d streamer-spark
	@echo "$(GREEN)✓ Spark streamer started$(NC)"

streamer-linux: ## Run Linux log streamer only
	@echo "$(BLUE)Starting Linux log streamer...$(NC)"
	@docker compose -f docker-compose.streamers.yml up -d streamer-linux
	@echo "$(GREEN)✓ Linux streamer started$(NC)"

streamer-apache: ## Run Apache log streamer only
	@echo "$(BLUE)Starting Apache log streamer...$(NC)"
	@docker compose -f docker-compose.streamers.yml up -d streamer-apache
	@echo "$(GREEN)✓ Apache streamer started$(NC)"

streamer-android: ## Run Android log streamer only
	@echo "$(BLUE)Starting Android log streamer...$(NC)"
	@docker compose -f docker-compose.streamers.yml up -d streamer-android
	@echo "$(GREEN)✓ Android streamer started$(NC)"

streamer-zookeeper: ## Run Zookeeper log streamer only
	@echo "$(BLUE)Starting Zookeeper log streamer...$(NC)"
	@docker compose -f docker-compose.streamers.yml up -d streamer-zookeeper
	@echo "$(GREEN)✓ Zookeeper streamer started$(NC)"

streamers-all: ## Run all log streamers
	@echo "$(BLUE)Starting all log streamers...$(NC)"
	@docker compose -f docker-compose.streamers.yml up -d
	@echo "$(GREEN)✓ All streamers started$(NC)"

streamers-custom: ## Run custom selection of streamers
	@echo "$(BLUE)Enter streamer names (comma-separated):$(NC)"
	@echo "Options: hdfs, spark, linux, apache, android, zookeeper"
	@read -p "Streamers: " streamers; \
	services=""; \
	IFS=',' read -ra ADDR <<< "$$streamers"; \
	for i in "$${ADDR[@]}"; do \
		name=$$(echo $$i | xargs); \
		services="$$services streamer-$${name}"; \
	done; \
	echo "$(BLUE)Starting: $$services$(NC)"; \
	docker compose -f docker-compose.streamers.yml up -d $$services

streamers-stop: ## Stop all streamers
	@echo "$(BLUE)Stopping all streamers...$(NC)"
	@docker compose -f docker-compose.streamers.yml down
	@echo "$(GREEN)✓ Streamers stopped$(NC)"

##@ Evaluation

evaluation-once: ## Run evaluation once (manual)
	@echo "$(BLUE)Running one-time evaluation...$(NC)"
	@source venv/bin/activate && python src/evaluation/run_evaluation.py --num-samples 20
	@echo "$(GREEN)✓ Evaluation complete$(NC)"

evaluation-quick: ## Quick evaluation (5 samples)
	@echo "$(BLUE)Running quick evaluation (5 samples)...$(NC)"
	@source venv/bin/activate && python src/evaluation/examples/simple_evaluation.py
	@echo "$(GREEN)✓ Quick evaluation complete$(NC)"

evaluation-full: ## Full evaluation (50 samples)
	@echo "$(BLUE)Running full evaluation (50 samples)...$(NC)"
	@source venv/bin/activate && python src/evaluation/run_evaluation.py --num-samples 50 --batch-size 5
	@echo "$(GREEN)✓ Full evaluation complete$(NC)"

evaluation-dataset: ## Generate evaluation dataset only (no evaluation)
	@echo "$(BLUE)Generating evaluation dataset...$(NC)"
	@source venv/bin/activate && python src/evaluation/examples/generate_dataset_only.py
	@echo "$(GREEN)✓ Dataset generated$(NC)"

evaluation-check: ## Check evaluation setup
	@echo "$(BLUE)Checking evaluation setup...$(NC)"
	@source venv/bin/activate && python src/evaluation/check_setup.py

evaluation-rebuild: ## Rebuild evaluation Docker container
	@echo "$(BLUE)Rebuilding evaluation container...$(NC)"
	@docker compose -f docker-compose.services.yml build rag-evaluation
	@echo "$(GREEN)✓ Evaluation container rebuilt$(NC)"
	@echo "$(YELLOW)Run 'make monitoring-restart' to restart with new image$(NC)"

evaluation-push-test-metrics: ## Push test RAGAS metrics to Grafana
	@echo "$(BLUE)Pushing test RAGAS metrics...$(NC)"
	@python3 scripts/push_test_metrics.py
	@echo "$(GREEN)✓ Test metrics pushed!$(NC)"
	@echo "$(YELLOW)View dashboard: http://localhost:3000/d/rag-evaluation$(NC)"

logs-check-clickhouse: ## Check logs in ClickHouse
	@echo "$(BLUE)Checking logs in ClickHouse...$(NC)"
	@docker exec mlops-for-small-language-models-team-1-clickhouse-1 clickhouse-client --query="SELECT COUNT(*) as total, level FROM default.parsed_logs GROUP BY level ORDER BY total DESC"
	@echo ""
	@docker exec mlops-for-small-language-models-team-1-clickhouse-1 clickhouse-client --query="SELECT COUNT(*) as total_logs FROM default.parsed_logs"
	@echo "$(GREEN)✓ Check complete$(NC)"
	@echo "$(GREEN)✓ Test logs pushed!$(NC)"
	@echo "$(YELLOW)Open dashboard: http://localhost:3000/d/log-streaming-main$(NC)"

logs-agent: ## View agent logs in real-time (verbose mode)
	@echo "$(BLUE)Following agent logs (CTRL+C to stop)...$(NC)"
	@docker compose -f docker-compose.services.yml logs -f api-agents

logs-agent-recent: ## View recent agent logs (last 50 lines)
	@docker compose -f docker-compose.services.yml logs --tail 50 api-agents

evaluation-check-metrics: ## Check if RAGAS metrics are in Prometheus
	@echo "$(BLUE)Checking RAGAS metrics in Prometheus...$(NC)"
	@echo ""
	@echo "$(YELLOW)Checking Pushgateway:$(NC)"
	@curl -s http://localhost:9091/metrics | grep "^rag_" || echo "$(RED)No RAG metrics found in Pushgateway$(NC)"
	@echo ""
	@echo "$(YELLOW)Checking Prometheus:$(NC)"
	@curl -s 'http://localhost:9090/api/v1/query?query=rag_faithfulness_score' | python3 -c "import sys, json; data=json.load(sys.stdin); result=data['data']['result']; print('✓ Faithfulness:', result[0]['value'][1] if result else '✗ No data')" 2>/dev/null || echo "$(RED)Failed to query Prometheus$(NC)"
	@curl -s 'http://localhost:9090/api/v1/query?query=rag_evaluation_last_run_timestamp' | python3 -c "import sys, json; data=json.load(sys.stdin); result=data['data']['result']; print('✓ Last run timestamp:', result[0]['value'][1] if result else '✗ No data')" 2>/dev/null || echo "$(RED)Failed to query Prometheus$(NC)"
	@curl -s 'http://localhost:9090/api/v1/query?query=time()-rag_evaluation_last_run_timestamp' | python3 -c "import sys, json; data=json.load(sys.stdin); result=data['data']['result']; print('✓ Seconds since last run:', result[0]['value'][1] if result else '✗ No data')" 2>/dev/null || echo "$(RED)Failed to query Prometheus$(NC)"

##@ Monitoring

monitoring: ## Start monitoring stack (scheduled evaluation + dashboards)
	@echo "$(BLUE)Starting monitoring stack...$(NC)"
	@./start_monitoring.sh

monitoring-stop: ## Stop monitoring stack
	@echo "$(BLUE)Stopping monitoring stack...$(NC)"
	@docker compose -f docker-compose.services.yml --profile monitoring down
	@echo "$(GREEN)✓ Monitoring stopped$(NC)"

monitoring-restart: ## Restart monitoring stack (useful after rebuild)
	@echo "$(BLUE)Restarting monitoring stack...$(NC)"
	@docker compose -f docker-compose.services.yml --profile monitoring down
	@docker compose -f docker-compose.services.yml --profile monitoring up -d
	@echo "$(GREEN)✓ Monitoring restarted$(NC)"

dashboard: ## Open Grafana dashboard in browser
	@echo "$(BLUE)Opening Grafana dashboard...$(NC)"
	@open http://localhost:3000 2>/dev/null || xdg-open http://localhost:3000 2>/dev/null || echo "$(YELLOW)Open manually: http://localhost:3000$(NC)"

dashboard-logs: ## Open Log Streaming dashboard in browser
	@echo "$(BLUE)Opening Log Streaming Dashboard...$(NC)"
	@open http://localhost:3000/d/log-streaming-main 2>/dev/null || xdg-open http://localhost:3000/d/log-streaming-main 2>/dev/null || echo "$(YELLOW)Open manually: http://localhost:3000/d/log-streaming-main$(NC)"

dashboard-services: ## Open Service Monitoring dashboard in browser
	@echo "$(BLUE)Opening Service Monitoring Dashboard...$(NC)"
	@open http://localhost:3000/d/service-monitoring 2>/dev/null || xdg-open http://localhost:3000/d/service-monitoring 2>/dev/null || echo "$(YELLOW)Open manually: http://localhost:3000/d/service-monitoring$(NC)"

dashboard-ragas: ## Open RAGAS Evaluation dashboard in browser
	@echo "$(BLUE)Opening RAGAS Evaluation Dashboard...$(NC)"
	@open http://localhost:3000/d/rag-evaluation 2>/dev/null || xdg-open http://localhost:3000/d/rag-evaluation 2>/dev/null || echo "$(YELLOW)Open manually: http://localhost:3000/d/rag-evaluation$(NC)"

prometheus: ## Open Prometheus UI in browser
	@echo "$(BLUE)Opening Prometheus UI...$(NC)"
	@open http://localhost:9090 2>/dev/null || xdg-open http://localhost:9090 2>/dev/null || echo "$(YELLOW)Open manually: http://localhost:9090$(NC)"

##@ Pipeline (Full Workflow)

pipeline-start: ## Start complete pipeline (services + streamers + monitoring)
	@echo "$(BLUE)========================================$(NC)"
	@echo "$(BLUE)  Starting Complete Pipeline$(NC)"
	@echo "$(BLUE)========================================$(NC)"
	@echo ""
	@$(MAKE) --no-print-directory services
	@sleep 5
	@$(MAKE) --no-print-directory streamers-menu
	@sleep 3
	@$(MAKE) --no-print-directory monitoring
	@echo ""
	@echo "$(GREEN)✓ Complete pipeline started!$(NC)"
	@$(MAKE) --no-print-directory status

pipeline-stop: ## Stop complete pipeline
	@echo "$(BLUE)Stopping complete pipeline...$(NC)"
	@$(MAKE) --no-print-directory streamers-stop
	@$(MAKE) --no-print-directory monitoring-stop
	@$(MAKE) --no-print-directory services-stop
	@echo "$(GREEN)✓ Pipeline stopped$(NC)"

##@ Monitoring & Logs

status: ## Show status of all services
	@echo "$(BLUE)========================================$(NC)"
	@echo "$(BLUE)  Service Status$(NC)"
	@echo "$(BLUE)========================================$(NC)"
	@echo ""
	@echo "$(YELLOW)Core Services:$(NC)"
	@docker compose -f docker-compose.services.yml ps --format "table {{.Name}}\t{{.Status}}\t{{.Ports}}"
	@echo ""
	@echo "$(YELLOW)Streamers:$(NC)"
	@docker compose -f docker-compose.streamers.yml ps --format "table {{.Name}}\t{{.Status}}" 2>/dev/null || echo "No streamers running"

logs: ## Show logs for all services
	@echo "$(BLUE)Showing logs (Ctrl+C to exit)...$(NC)"
	@docker compose -f docker-compose.services.yml logs -f

logs-evaluation: ## Show evaluation service logs
	@echo "$(BLUE)Showing evaluation logs (Ctrl+C to exit)...$(NC)"
	@docker compose -f docker-compose.services.yml logs -f rag-evaluation

logs-streamers: ## Show streamer logs
	@echo "$(BLUE)Showing streamer logs (Ctrl+C to exit)...$(NC)"
	@docker compose -f docker-compose.streamers.yml logs -f

##@ Testing & Validation

test: ## Run basic tests to verify setup
	@echo "$(BLUE)Running tests...$(NC)"
	@echo "$(YELLOW)1. Checking Qdrant...$(NC)"
	@curl -s http://localhost:6333/collections | grep -q "collections" && echo "$(GREEN)✓ Qdrant OK$(NC)" || echo "$(RED)✗ Qdrant FAIL$(NC)"
	@echo "$(YELLOW)2. Checking ClickHouse...$(NC)"
	@curl -s http://localhost:8123/ping | grep -q "Ok" && echo "$(GREEN)✓ ClickHouse OK$(NC)" || echo "$(RED)✗ ClickHouse FAIL$(NC)"
	@echo "$(YELLOW)3. Checking Prometheus...$(NC)"
	@curl -s http://localhost:9090/-/healthy | grep -q "Prometheus" && echo "$(GREEN)✓ Prometheus OK$(NC)" || echo "$(RED)✗ Prometheus FAIL$(NC)"
	@echo "$(YELLOW)4. Checking Grafana...$(NC)"
	@curl -s http://localhost:3000/api/health | grep -q "ok" && echo "$(GREEN)✓ Grafana OK$(NC)" || echo "$(RED)✗ Grafana FAIL$(NC)"

health: ## Check health of all services
	@echo "$(BLUE)Checking service health...$(NC)"
	@$(MAKE) --no-print-directory test

##@ Cleanup

clean-logs: ## Remove evaluation logs and results
	@echo "$(BLUE)Cleaning evaluation results...$(NC)"
	@rm -rf evaluation_results/
	@echo "$(GREEN)✓ Logs cleaned$(NC)"

clean-docker: ## Remove all Docker containers and volumes
	@echo "$(RED)⚠ This will remove all containers and volumes!$(NC)"
	@read -p "Are you sure? [y/N] " -n 1 -r; \
	echo; \
	if [[ $$REPLY =~ ^[Yy]$$ ]]; then \
		docker compose -f docker-compose.services.yml --profile monitoring down -v; \
		docker compose -f docker-compose.streamers.yml down -v; \
		echo "$(GREEN)✓ Docker cleaned$(NC)"; \
	else \
		echo "$(YELLOW)Cancelled$(NC)"; \
	fi

clean-all: clean-logs ## Clean everything (logs + Docker)
	@$(MAKE) --no-print-directory clean-docker

restart: ## Restart all services
	@echo "$(BLUE)Restarting all services...$(NC)"
	@$(MAKE) --no-print-directory services-stop
	@sleep 2
	@$(MAKE) --no-print-directory services
	@echo "$(GREEN)✓ Services restarted$(NC)"

##@ Quick Commands

dev: services ## Quick start for development (services only)
	@echo "$(GREEN)✓ Development environment ready$(NC)"
	@echo ""
	@echo "$(YELLOW)Next steps:$(NC)"
	@echo "  1. Run streamers: make streamers-menu"
	@echo "  2. Run evaluation: make evaluation-quick"
	@echo "  3. View dashboard: make dashboard"

prod: pipeline-start ## Start production setup (full pipeline)

quick-test: services evaluation-quick ## Quick test: start services + run quick evaluation

demo: ## Quick demo: start everything and run evaluation
	@echo "$(BLUE)========================================$(NC)"
	@echo "$(BLUE)  Starting Demo$(NC)"
	@echo "$(BLUE)========================================$(NC)"
	@$(MAKE) --no-print-directory services
	@sleep 5
	@$(MAKE) --no-print-directory streamer-linux
	@echo "$(YELLOW)Waiting for logs to be indexed (30s)...$(NC)"
	@sleep 30
	@$(MAKE) --no-print-directory evaluation-quick
	@echo ""
	@echo "$(GREEN)✓ Demo complete!$(NC)"
	@echo "$(YELLOW)Open dashboard: make dashboard$(NC)"

##@ Information

info: ## Show useful endpoints and information
	@echo "$(BLUE)========================================$(NC)"
	@echo "$(BLUE)  System Information$(NC)"
	@echo "$(BLUE)========================================$(NC)"
	@echo ""
	@echo "$(YELLOW)Web Interfaces:$(NC)"
	@echo "  Grafana Dashboard: http://localhost:3000"
	@echo "  Prometheus:        http://localhost:9090"
	@echo "  Qdrant:            http://localhost:6333/dashboard"
	@echo ""
	@echo "$(YELLOW)Database Ports:$(NC)"
	@echo "  Qdrant:      6333"
	@echo "  ClickHouse:  8123 (HTTP), 9000 (Native)"
	@echo "  Prometheus:  9090"
	@echo "  Pushgateway: 9091"
	@echo ""
	@echo "$(YELLOW)Useful Commands:$(NC)"
	@echo "  make status              - Show service status"
	@echo "  make logs-evaluation     - View evaluation logs"
	@echo "  make streamers-menu      - Select streamers interactively"
	@echo "  make evaluation-quick    - Run quick test"
	@echo "  make dashboard           - Open Grafana"
	@echo ""
	@echo "$(YELLOW)Documentation:$(NC)"
	@echo "  README.md"
	@echo "  docs/MONITORING_SETUP.md"
	@echo "  docs/DASHBOARD_SUMMARY.md"
	@echo "  docs/OLLAMA_RAGAS_UPDATE.md"
	@echo "  docs/ - All documentation"


# ============================================================================
# 🚀 Fresh Start Commands
# ============================================================================

fresh-start: ## 🚀 Start from scratch (stops everything, starts ALL services)
	@echo "$(BLUE)════════════════════════════════════════════════════════════$(NC)"
	@echo "$(BLUE)  🚀 Starting from Scratch - Full Stack$(NC)"
	@echo "$(BLUE)════════════════════════════════════════════════════════════$(NC)"
	@echo ""
	@echo "$(YELLOW)Step 1: Stopping all containers...$(NC)"
	@$(MAKE) --no-print-directory clean
	@echo ""
	@echo "$(YELLOW)Step 2: Starting all services...$(NC)"
	@$(MAKE) --no-print-directory services-full
	@echo ""
	@echo "$(YELLOW)Step 3: Waiting for services to initialize...$(NC)"
	@sleep 10
	@echo ""
	@echo "$(YELLOW)Step 4: Checking service health...$(NC)"
	@$(MAKE) --no-print-directory status
	@echo ""
	@echo "$(GREEN)════════════════════════════════════════════════════════════$(NC)"
	@echo "$(GREEN)  ✅ Fresh start complete! All services running$(NC)"
	@echo "$(GREEN)════════════════════════════════════════════════════════════$(NC)"
	@echo ""
	@echo "$(BLUE)📊 Services running:$(NC)"
	@echo "  • Grafana:     http://localhost:3000 (user: admin, pass: admin)"
	@echo "  • OpenWebUI:   http://localhost:3001"
	@echo "  • API Agents:  http://localhost:8000"
	@echo "  • Prometheus:  http://localhost:9090"
	@echo "  • ClickHouse:  http://localhost:8123"
	@echo "  • Qdrant:      http://localhost:6333"
	@echo ""
	@echo "$(BLUE)🎯 Next steps:$(NC)"
	@echo "  1. Start streamers:    $(GREEN)make streamers-menu$(NC)"
	@echo "  2. View dashboards:    $(GREEN)make dashboard-logs$(NC)"
	@echo "  3. Chat with agent:    $(GREEN)Open http://localhost:3001$(NC)"
	@echo "  4. Run evaluation:     $(GREEN)make evaluation$(NC)"
	@echo "  5. View all commands:  $(GREEN)make help$(NC)"
	@echo ""

reset: ## 🔥 Nuclear option: delete ALL data and start fresh
	@echo "$(RED)════════════════════════════════════════════════════════════$(NC)"
	@echo "$(RED)  ⚠️  NUCLEAR RESET - ALL DATA WILL BE DELETED$(NC)"
	@echo "$(RED)════════════════════════════════════════════════════════════$(NC)"
	@echo ""
	@echo "$(RED)This will permanently delete:$(NC)"
	@echo "  • All logs in ClickHouse"
	@echo "  • All vectors in Qdrant"
	@echo "  • All Prometheus metrics"
	@echo "  • All Grafana settings"
	@echo ""
	@read -p "Type 'DELETE' to confirm: " confirm; \
	if [ "$$confirm" = "DELETE" ]; then \
		echo ""; \
		echo "$(YELLOW)Step 1: Stopping all containers...$(NC)"; \
		docker compose -f docker-compose.services.yml down -v 2>/dev/null || true; \
		docker compose -f docker-compose.streamers.yml down -v 2>/dev/null || true; \
		docker compose -f docker-compose.evaluation.yml down -v 2>/dev/null || true; \
		echo "$(GREEN)✓ Containers stopped and volumes removed$(NC)"; \
		echo ""; \
		echo "$(YELLOW)Step 2: Starting all services...$(NC)"; \
		$(MAKE) --no-print-directory services-full; \
		echo ""; \
		echo "$(YELLOW)Step 3: Waiting for services...$(NC)"; \
		sleep 15; \
		echo ""; \
		echo "$(GREEN)════════════════════════════════════════════════════════════$(NC)"; \
		echo "$(GREEN)  ✅ Reset complete! All services running with clean slate$(NC)"; \
		echo "$(GREEN)════════════════════════════════════════════════════════════$(NC)"; \
		echo ""; \
		echo "$(BLUE)🎯 Next: Start a streamer to populate with data$(NC)"; \
		echo "  $(GREEN)make streamer-android$(NC)"; \
		echo ""; \
	else \
		echo "$(YELLOW)Reset cancelled$(NC)"; \
	fi

quick-start: fresh-start ## Alias for fresh-start

# Verification commands
verify: ## Verify all services are working
	@echo "$(BLUE)Verifying services...$(NC)"
	@echo ""
	@echo "$(YELLOW)Checking ClickHouse...$(NC)"
	@docker exec mlops-for-small-language-models-team-1-clickhouse-1 clickhouse-client --query="SELECT 1" >/dev/null 2>&1 && echo "  $(GREEN)✓ ClickHouse OK$(NC)" || echo "  $(RED)✗ ClickHouse not responding$(NC)"
	@echo ""
	@echo "$(YELLOW)Checking Qdrant...$(NC)"
	@curl -s http://localhost:6333/health >/dev/null 2>&1 && echo "  $(GREEN)✓ Qdrant OK$(NC)" || echo "  $(RED)✗ Qdrant not responding$(NC)"
	@echo ""
	@echo "$(YELLOW)Checking Prometheus...$(NC)"
	@curl -s http://localhost:9090/-/healthy >/dev/null 2>&1 && echo "  $(GREEN)✓ Prometheus OK$(NC)" || echo "  $(RED)✗ Prometheus not responding$(NC)"
	@echo ""
	@echo "$(YELLOW)Checking Grafana...$(NC)"
	@curl -s http://localhost:3000/api/health >/dev/null 2>&1 && echo "  $(GREEN)✓ Grafana OK$(NC)" || echo "  $(RED)✗ Grafana not responding$(NC)"
	@echo ""
	@echo "$(YELLOW)Checking data in ClickHouse...$(NC)"
	@docker exec mlops-for-small-language-models-team-1-clickhouse-1 clickhouse-client --query="SELECT COUNT(*) as total FROM default.parsed_logs" 2>/dev/null | head -1 | xargs -I {} echo "  $(GREEN)✓ {} logs in ClickHouse$(NC)"
	@echo ""

