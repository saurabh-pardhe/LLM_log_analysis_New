#!/usr/bin/env python3
"""
Check if RAGAS evaluation setup is ready.
Validates dependencies, connections, and configuration.
"""

import os
import sys


def check_dependencies():
    """Check if required packages are installed."""
    print("\n[1/5] Checking dependencies...")
    
    required = {
        "ragas": "ragas",
        "datasets": "datasets",
        "qdrant_client": "qdrant-client",
        "pandas": "pandas",
        "openai": "openai",
    }
    
    missing = []
    for module, package in required.items():
        try:
            __import__(module)
            print(f"  ✓ {package}")
        except ImportError:
            print(f"  ✗ {package} (missing)")
            missing.append(package)
    
    if missing:
        print(f"\n  ⚠️  Missing packages: {', '.join(missing)}")
        print("  Install with: pip install -r requirements.txt")
        return False
    
    print("  ✓ All dependencies installed")
    return True


def check_openai_key():
    """Check if OpenAI API key is set."""
    print("\n[2/5] Checking OpenAI API key...")
    
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        print("  ✗ OPENAI_API_KEY not set")
        print("  Set with: export OPENAI_API_KEY='sk-your-key-here'")
        return False
    
    if not api_key.startswith("sk-"):
        print("  ⚠️  API key format looks incorrect")
        return False
    
    print(f"  ✓ OpenAI API key set (***{api_key[-8:]})")
    return True


def check_qdrant():
    """Check if Qdrant is accessible."""
    print("\n[3/5] Checking Qdrant connection...")
    
    try:
        from qdrant_client import QdrantClient
        
        host = os.getenv("QDRANT_HOST", "localhost")
        port = int(os.getenv("QDRANT_PORT", "6333"))
        
        print(f"  Connecting to {host}:{port}...")
        client = QdrantClient(host=host, port=port, timeout=5)
        
        collections = client.get_collections()
        print(f"  ✓ Qdrant connected")
        print(f"  Found {len(collections.collections)} collection(s):")
        
        for col in collections.collections:
            info = client.get_collection(col.name)
            print(f"    - {col.name}: {info.points_count} points")
        
        # Check for log_vectors collection
        log_vectors = [c for c in collections.collections if c.name == "log_vectors"]
        if not log_vectors:
            print("\n  ⚠️  'log_vectors' collection not found")
            print("  You may need to run your log ingestion pipeline first")
            return True  # Not a fatal error
        
        return True
        
    except Exception as e:
        print(f"  ✗ Qdrant connection failed: {e}")
        print("  Make sure Qdrant is running: docker-compose up -d qdrant")
        return False


def check_clickhouse():
    """Check if ClickHouse is accessible."""
    print("\n[4/5] Checking ClickHouse connection...")
    
    try:
        import httpx
        
        host = os.getenv("CLICKHOUSE_HOST", "localhost")
        port = int(os.getenv("CLICKHOUSE_PORT", "8123"))
        
        print(f"  Connecting to {host}:{port}...")
        
        with httpx.Client(timeout=5) as client:
            response = client.get(f"http://{host}:{port}/ping")
            
            if response.status_code == 200:
                print("  ✓ ClickHouse connected")
                return True
            else:
                print(f"  ✗ ClickHouse returned status {response.status_code}")
                return False
                
    except Exception as e:
        print(f"  ✗ ClickHouse connection failed: {e}")
        print("  Make sure ClickHouse is running: docker-compose up -d clickhouse")
        return False


def check_agent():
    """Check if LangGraph agent can be imported."""
    print("\n[5/5] Checking LangGraph agent...")
    
    try:
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
        from api_agents.agents.agents import LogRAGLangGraphAgent, GraphConfig
        
        print("  ✓ Agent imports successful")
        
        # Try to initialize (won't actually connect)
        config = GraphConfig(
            qdrant_host=os.getenv("QDRANT_HOST", "localhost"),
            clickhouse_host=os.getenv("CLICKHOUSE_HOST", "localhost"),
        )
        print("  ✓ Agent configuration created")
        
        return True
        
    except Exception as e:
        print(f"  ✗ Agent import/init failed: {e}")
        print("  Check that api_agents module is properly installed")
        return False


def main():
    """Run all checks."""
    print("="*60)
    print("RAGAS EVALUATION SETUP CHECK")
    print("="*60)
    
    checks = [
        check_dependencies(),
        check_openai_key(),
        check_qdrant(),
        check_clickhouse(),
        check_agent(),
    ]
    
    print("\n" + "="*60)
    print("SUMMARY")
    print("="*60)
    
    passed = sum(checks)
    total = len(checks)
    
    print(f"\nPassed: {passed}/{total} checks")
    
    if passed == total:
        print("\n✅ Setup is ready! You can now run:")
        print("   python examples/simple_evaluation.py")
        print("   python run_evaluation.py --num-samples 20")
        return 0
    else:
        print("\n⚠️  Some checks failed. Please fix the issues above.")
        print("\nQuick fixes:")
        print("  1. Install dependencies: pip install -r requirements.txt")
        print("  2. Set API key: export OPENAI_API_KEY='your-key'")
        print("  3. Start services: docker-compose up -d")
        return 1


if __name__ == "__main__":
    sys.exit(main())

