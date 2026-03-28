"""AI sourcing agent - searches the web to find deals for WTB items."""

import os
import json
import anthropic

client = None


def get_client():
    global client
    if client is None:
        api_key = os.environ.get('ANTHROPIC_API_KEY', '')
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY not set")
        client = anthropic.Anthropic(api_key=api_key)
    return client


def build_system_prompt(opp):
    """Build the system prompt with opportunity context."""
    budget_str = ""
    if opp.get('budget_low') and opp.get('budget_high') and opp['budget_low'] != opp['budget_high']:
        budget_str = f"${opp['budget_low']:.0f} - ${opp['budget_high']:.0f}"
    elif opp.get('budget_low'):
        budget_str = f"${opp['budget_low']:.0f}"
    elif opp.get('budget_high'):
        budget_str = f"${opp['budget_high']:.0f}"
    else:
        budget_str = "not specified"

    return f"""You are a sourcing agent for a reseller. Your job is to find the best deal on an item that a Reddit buyer is looking for.

BUYER'S REQUEST:
- Item: {opp.get('item_name', 'Unknown')}
- Subreddit: r/{opp.get('subreddit', '')}
- Category: {opp.get('category', '')}
- Budget: {budget_str}
- Location: {opp.get('location', 'USA')}
- Original post title: {opp.get('title', '')}

YOUR TASK:
Search the internet and find the BEST current deals on this exact item or close alternatives. For each deal you find, provide:
1. Price (including shipping if possible)
2. Condition (new/used/refurbished)
3. Source/platform
4. Direct link

Then calculate the PROFIT:
- Sell price: buyer's budget
- Source cost: best price you found
- Shipping to buyer: estimate based on item weight/size
- PayPal G&S fee: 3% of sell price
- PROFIT = sell price - source cost - shipping - PayPal fee
- MARGIN % = profit / sell price × 100

IMPORTANT GUIDELINES:
- Search eBay, Amazon, AliExpress, Google Shopping, and any category-specific retailers
- Look for both new AND used listings
- Check completed/sold eBay listings to understand fair market value
- If the item is rare or discontinued, note that and suggest alternatives
- Be concise and data-driven. Lead with the best deal.
- Use USD prices throughout
- If the buyer hasn't specified a budget, estimate based on market prices"""


def chat_stream(opp, messages):
    """
    Stream a response from the sourcing agent.
    Yields chunks of text as they come in.
    """
    c = get_client()
    system = build_system_prompt(opp)

    # If this is the first message, auto-generate the initial search
    if not messages:
        messages = [{"role": "user", "content": f"Find me the best deal on: {opp.get('item_name', 'this item')}"}]

    with c.messages.stream(
        model="claude-sonnet-4-6",
        max_tokens=2000,
        system=system,
        tools=[{"type": "web_search_20250305", "name": "web_search", "max_uses": 5}],
        messages=messages,
    ) as stream:
        for event in stream:
            if hasattr(event, 'type'):
                if event.type == 'content_block_start':
                    if hasattr(event.content_block, 'type') and event.content_block.type == 'text':
                        pass  # text block starting
                elif event.type == 'content_block_delta':
                    if hasattr(event.delta, 'text'):
                        yield {"type": "text", "content": event.delta.text}
                elif event.type == 'content_block_stop':
                    pass
                elif event.type == 'message_start':
                    pass
                elif event.type == 'message_delta':
                    pass
                elif event.type == 'message_stop':
                    yield {"type": "done"}


def chat_sync(opp, messages):
    """
    Non-streaming version - returns the full response.
    Used as fallback if streaming has issues.
    """
    c = get_client()
    system = build_system_prompt(opp)

    if not messages:
        messages = [{"role": "user", "content": f"Find me the best deal on: {opp.get('item_name', 'this item')}"}]

    response = c.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=2000,
        system=system,
        tools=[{"type": "web_search_20250305", "name": "web_search", "max_uses": 5}],
        messages=messages,
    )

    # Extract text from response
    text_parts = []
    for block in response.content:
        if block.type == "text":
            text_parts.append(block.text)

    return "\n".join(text_parts)
