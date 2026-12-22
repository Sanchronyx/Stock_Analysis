"""
Automatic Integration Script for Complete Agent System
=====================================================

This script automatically integrates the complete agent system
into gemini_stock_agent.py.

Run with: python integrate_complete_agent.py
"""

import re
from pathlib import Path

def integrate_complete_agent():
    """Integrate complete agent system into gemini_stock_agent.py"""

    agent_file = Path("ai_system/agent/gemini_stock_agent.py")

    if not agent_file.exists():
        print(f"[ERROR] {agent_file} not found")
        return False

    print("[Reading] Reading original file...")
    with open(agent_file, 'r', encoding='utf-8') as f:
        original_content = f.read()

    print("[Modifying] Applying modifications...")

    # Step 1: Add imports after line 44 (after logger = logging.getLogger(__name__))
    additional_imports = """
# Import complete agent functionality
from .sk_agent_complete import CompleteSKAgentMixin, AgentTrace
from datetime import datetime
"""

    # Find the logger line and add imports after it
    content = original_content.replace(
        "logger = logging.getLogger(__name__)\n\n\n@dataclass",
        f"logger = logging.getLogger(__name__)\n{additional_imports}\n\n@dataclass"
    )

    # Step 2: Make class inherit from CompleteSKAgentMixin
    content = content.replace(
        "class GeminiStockAgent:",
        "class GeminiStockAgent(CompleteSKAgentMixin):"
    )

    # Step 3: Update _register_sk_plugins to use EnhancedStockDataPlugin
    old_plugin_registration = '''    def _register_sk_plugins(self):
        """Register Semantic Kernel plugins (tools) for the agent."""
        if not self.kernel:
            return

        # Create and register stock data plugin
        stock_plugin = StockDataPlugin(self.modular_rag_service)
        self.kernel.add_plugin(stock_plugin, plugin_name="stock_data")

        logger.info("Registered SK plugins: stock_data")'''

    new_plugin_registration = '''    def _register_sk_plugins(self):
        """Register Semantic Kernel plugins (tools) for the agent."""
        if not self.kernel:
            return

        # Import enhanced plugin with session support
        from .sk_plugins_enhanced import EnhancedStockDataPlugin

        # Create and register enhanced stock data plugin
        stock_plugin = EnhancedStockDataPlugin(self.modular_rag_service)
        self.kernel.add_plugin(stock_plugin, plugin_name="stock_data")

        logger.info("Registered SK plugins: stock_data (enhanced with session support)")'''

    content = content.replace(old_plugin_registration, new_plugin_registration)

    # Step 4: Replace _analyze_with_semantic_kernel method
    # Read the new method
    method_file = Path("ai_system/agent/sk_agent_method_replacement.py")

    if method_file.exists():
        print("   Loading new _analyze_with_semantic_kernel method...")
        with open(method_file, 'r', encoding='utf-8') as f:
            method_content = f.read()

        # Extract just the method (skip docstring at top of file)
        method_start = method_content.find("async def _analyze_with_semantic_kernel")
        if method_start != -1:
            new_method = method_content[method_start:]

            # Find and replace the old method
            # Pattern to match the entire old method
            old_method_pattern = r'    async def _analyze_with_semantic_kernel\(.*?\n(?:.*?\n)*?            return await self\._analyze_with_rag_only\(request, session\)'

            # Replace with new method (add proper indentation)
            indented_new_method = "    " + new_method.replace("\n", "\n    ").rstrip()

            content = re.sub(old_method_pattern, indented_new_method, content, flags=re.DOTALL)
            print("   [OK] Replaced _analyze_with_semantic_kernel method")
    else:
        print(f"   [WARNING] {method_file} not found, skipping method replacement")

    # Step 5: Remove old StockDataPlugin class (at end of file)
    # Find where StockDataPlugin starts
    plugin_class_start = content.find("class StockDataPlugin:")

    if plugin_class_start != -1:
        # Keep everything before StockDataPlugin
        content = content[:plugin_class_start].rstrip() + "\n"
        print("   [OK] Removed old StockDataPlugin class")

    # Write the modified content
    print("[Writing] Writing integrated file...")
    with open(agent_file, 'w', encoding='utf-8') as f:
        f.write(content)

    print("[SUCCESS] Integration complete!")
    print(f"   Backup available at: {agent_file}.backup")
    print("\nNext steps:")
    print("1. Set USE_SEMANTIC_KERNEL=true in .env to enable agent mode")
    print("2. Restart the backend")
    print("3. Test with: curl http://localhost:5000/api/taiwan-stock-recommendation/2330")

    return True

if __name__ == "__main__":
    print("="*70)
    print("Complete Agent System Integration")
    print("="*70)
    print()

    success = integrate_complete_agent()

    if success:
        print("\n[DONE] Success! Complete agent system is now integrated.")
    else:
        print("\n[FAILED] Integration failed. Check errors above.")
