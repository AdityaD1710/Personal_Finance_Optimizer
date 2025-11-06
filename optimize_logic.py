# optimize_logic.py - FIXED GOAL PROGRESS VERSION
from typing import List, Dict, Tuple

# Priority order for categories
CATEGORY_PRIORITY = {
    'Mandatory': 1,
    'Smart Monthly Goal': 2,
    'Dream Goal': 3,
    'Optional Want': 4,
    'groceries': 3,
    'transport': 2,
    'entertainment': 4,
    'utilities': 1,
    'health': 1,
    'shopping': 4,
    'education': 2,
    'other': 3
}

def knapsack_optimization(budget: float, expenses: List[Dict]) -> Tuple[List[Dict], float]:
    """
    0/1 Knapsack that maximizes *utility per rupee*.
    Returns (selected_items, total_spent).
    """
    if not expenses or budget <= 0:
        return [], 0.0

    # Work in paise (1 ₹ = 100 paise) to avoid floating point issues
    W = int(budget * 100)
    costs = [int(e["cost"] * 100) for e in expenses]

    # Scaled density: (utility / cost) * 1000 → integer
    values = []
    for e, c in zip(expenses, costs):
        density = e["utility"] / e["cost"]
        values.append(int(density * 1000))

    n = len(expenses)
    dp = [[0] * (W + 1) for _ in range(n + 1)]

    # Fill DP table
    for i in range(1, n + 1):
        for w in range(W + 1):
            if costs[i - 1] <= w:
                dp[i][w] = max(dp[i - 1][w],
                               dp[i - 1][w - costs[i - 1]] + values[i - 1])
            else:
                dp[i][w] = dp[i - 1][w]

    # Backtrack to find selected items
    w = W
    selected = []
    for i in range(n, 0, -1):
        if dp[i][w] != dp[i - 1][w]:
            selected.append(expenses[i - 1])
            w -= costs[i - 1]

    total_spent = sum(it["cost"] for it in selected)
    return selected[::-1], total_spent


def greedy_optimize(expenses: List[Dict], budget: float) -> Tuple[List[Dict], float]:
    """
    Greedy optimization based on utility/cost ratio.
    Returns (selected_items, total_spent).
    """
    items = sorted(
        expenses, 
        key=lambda x: x['utility'] / x['cost'] if x['cost'] > 0 else 0, 
        reverse=True
    )
    
    selected = []
    spent = 0.0
    
    for item in items:
        if spent + item['cost'] <= budget:
            selected.append({
                **item, 
                'allocated': item['cost'], 
                'fraction': 1.0
            })
            spent += item['cost']
    
    return selected, spent


def knapsack_dp_fractional(items: List[Dict], capacity: float) -> Tuple[List[Dict], float]:
    """
    DP-based knapsack with fractional remainder handling.
    Returns (selected_items, total_spent).
    """
    if not items or capacity <= 0:
        return [], 0.0
    
    n = len(items)
    dp = [0.0] * (int(capacity) + 1)
    
    # Fill DP table
    for item in items:
        cost = int(item['cost'])
        util = item['utility']
        for w in range(int(capacity), cost - 1, -1):
            dp[w] = max(dp[w], dp[w - cost] + util)
    
    # Backtrack to find selected items
    selected = []
    w = int(capacity)
    
    for item in reversed(items):
        cost = int(item['cost'])
        if w >= cost and dp[w] == dp[w - cost] + item['utility']:
            selected.append({
                **item, 
                'allocated': cost, 
                'fraction': 1.0
            })
            w -= cost
    
    # Handle fractional remainder
    remaining = capacity - sum(s['allocated'] for s in selected)
    if remaining > 0 and items:
        selected_names = [s.get('name', s.get('category')) for s in selected]
        candidates = [
            i for i in items 
            if i.get('name', i.get('category')) not in selected_names
        ]
        
        if candidates:
            best = max(candidates, key=lambda x: x['utility'] / x['cost'])
            frac = min(remaining, best['cost']) / best['cost']
            allocated = min(remaining, best['cost'])
            selected.append({
                **best, 
                'allocated': allocated, 
                'fraction': frac
            })
    
    total_spent = sum(s['allocated'] for s in selected)
    return selected, total_spent


def optimize_budget(
    budget: float, 
    expenses: List[Dict], 
    goal_target: float = 0, 
    goal_monthly: float = 0,
    goal_saved: float = 0,  # Track how much is already saved
    use_advanced: bool = True
) -> Dict:
    """
    Main optimization function combining multiple strategies.
    
    Args:
        budget: Total available budget
        expenses: List of expense dictionaries
        goal_target: Target amount for dream goal
        goal_monthly: Monthly contribution towards goal
        goal_saved: Amount already saved towards goal
        use_advanced: If True, use advanced multi-phase optimization
        
    Returns:
        Dictionary with optimization results
    """
    if not expenses:
        return {"error": "No expenses provided"}
    
    if budget <= 0:
        return {"error": "Budget must be positive"}
    
    # Normalize expense data
    normalized_expenses = []
    for e in expenses:
        normalized = {
            'name': e.get('name', e.get('category', 'Unknown')),
            'category': e.get('category', 'other'),
            'cost': float(e.get('cost', 0)),
            'utility': int(e.get('utility', 5)),
            'description': e.get('description', ''),
            'mandatory': e.get('mandatory', False)
        }
        normalized_expenses.append(normalized)
    
    expenses = normalized_expenses
    
    # Simple optimization (original knapsack)
    if not use_advanced:
        selected, spent = knapsack_optimization(budget, expenses)
        rejected = [e for e in expenses if e not in selected]
        
        efficiency = int((spent / budget) * 100) if budget > 0 else 0
        badge = (
            "Budget Master" if efficiency >= 90 else
            "Budget Pro" if efficiency >= 75 else
            "Smart Saver" if efficiency >= 60 else
            "Beginner"
        )
        
        return {
            "optimized": selected,
            "rejected": rejected,
            "spent": round(spent, 2),
            "remaining_budget": round(budget - spent, 2),
            "efficiency": efficiency,
            "badge": badge,
            "message": "Budget optimized successfully!"
        }
    
    # Advanced multi-phase optimization
    approved = []
    rejected = []
    spent = 0.0
    
    # Categorize expenses with MANDATORY flag taking priority
    mandatory = []
    smart = []
    flexible = []
    
    for e in expenses:
        # If marked as mandatory, it goes to mandatory list regardless of category
        if e.get('mandatory', False):
            mandatory.append(e)
        else:
            category = e['category'].lower()
            priority = CATEGORY_PRIORITY.get(category, 3)
            
            if priority == 1 or category in ['utilities', 'health']:
                mandatory.append(e)
            elif priority == 2 or category in ['transport', 'education']:
                smart.append(e)
            else:
                flexible.append(e)
    
    # Add goal contribution as mandatory if specified
    goal_contribution = None
    if goal_monthly > 0 and goal_monthly <= budget and goal_target > 0:
        goal_contribution = {
            'name': f"Saving for Goal (₹{goal_target:,.0f})",
            'category': 'Mandatory',
            'cost': goal_monthly,
            'utility': 10,
            'is_goal_contribution': True,
            'description': f'Monthly contribution towards ₹{goal_target:,.0f} goal'
        }
        mandatory.append(goal_contribution)
    
    # Phase 1: Allocate mandatory and smart expenses (PRIORITY)
    for item in mandatory + smart:
        if spent + item['cost'] <= budget:
            approved.append({
                **item, 
                'allocated': item['cost'], 
                'fraction': 1.0, 
                'reason': 'Mandatory' if item in mandatory else 'Priority'
            })
            spent += item['cost']
        else:
            rejected.append({
                **item, 
                'reason': 'Budget exhausted'
            })
    
    remaining_budget = budget - spent
    
    # Phase 2: DP optimization on flexible expenses
    if remaining_budget > 0 and flexible:
        dp_selected, dp_spent = knapsack_dp_fractional(flexible, remaining_budget)
        
        for item in dp_selected:
            item['reason'] = 'DP Optimization'
        
        approved.extend(dp_selected)
        spent += dp_spent
        
        # Track rejected flexible items
        selected_names = [a.get('name', a.get('category')) for a in approved]
        for item in flexible:
            item_name = item.get('name', item.get('category'))
            if item_name not in selected_names:
                rejected.append({
                    **item, 
                    'reason': 'Not selected by DP'
                })
    else:
        # All flexible items rejected due to no remaining budget
        for item in flexible:
            rejected.append({
                **item, 
                'reason': 'Insufficient budget'
            })
    
    # Calculate metrics
    total_utility = sum(
        a['utility'] * a.get('fraction', 1.0) 
        for a in approved
    )
    
    # Greedy comparison for badge calculation
    all_expenses = expenses + ([goal_contribution] if goal_contribution else [])
    greedy_selected, _ = greedy_optimize(all_expenses, budget)
    greedy_utility = sum(
        s['utility'] * s.get('fraction', 1.0) 
        for s in greedy_selected
    )
    
    # FIXED: Goal progress - Calculate based on TOTAL progress toward dream goal
    goal_covered = sum(
        a.get('allocated', 0) 
        for a in approved 
        if a.get('is_goal_contribution', False)
    )
    
    # Calculate OVERALL progress toward the dream goal
    if goal_target > 0:
        # Total amount that will be saved after this month's contribution
        projected_total = goal_saved + goal_covered
        # Overall progress percentage toward the target
        goal_progress = min((projected_total / goal_target) * 100, 100)
        # Status based on overall progress
        goal_status = "Completed" if goal_progress >= 100 else "In Progress"
    else:
        goal_progress = 0
        goal_status = "Not Set"
    
    # Badge calculation - PROPERLY FIXED
    badges = []
    saved = budget - spent
    saved_pct = (saved / budget) * 100 if budget > 0 else 0
    efficiency = int((spent / budget) * 100) if budget > 0 else 0
    
    # Check if all mandatory and smart items are covered
    all_mandatory_smart_covered = all(
        any(
            a.get('name') == e.get('name') and 
            a.get('allocated', 0) >= e['cost'] 
            for a in approved
        )
        for e in mandatory + smart 
        if not e.get('is_goal_contribution', False)
    )
    
    # PROPERLY FIXED: Check if dream goal is ACTUALLY ACHIEVED
    # Goal Achiever should only trigger when the TOTAL saved amount >= target
    dream_goal_achieved = False
    if goal_target > 0:
        # Calculate projected savings after this month's contribution
        projected_total = goal_saved + goal_covered
        # Only award if we've reached or will reach the target
        dream_goal_achieved = (projected_total >= goal_target)
    
    # Check if any dream/flexible item is funded
    dream_funded = any(
        a.get('category', '').lower() in ['dream goal', 'entertainment', 'shopping'] 
        and a.get('allocated', 0) > 0 
        for a in approved
    )
    
    # Assign badges with corrected logic
    if total_utility >= greedy_utility * 0.95:
        badges.append("Budget Master")
    elif efficiency >= 85:
        badges.append("Budget Pro")
    
    if saved_pct >= 10:
        badges.append("Smart Saver")
    
    # FIXED: Only award Goal Achiever if dream goal is ACTUALLY achieved
    if dream_goal_achieved:
        badges.append("Goal Achiever")
    
    if dream_funded:
        badges.append("Dream Chaser")
    
    if not badges:
        badges = ["Keep Trying!"]
    
    # Primary badge for display
    primary_badge = badges[0]
    
    return {
        "optimized": approved,
        "approved": approved,
        "rejected": rejected,
        "spent": round(spent, 2),
        "total_spent": round(spent, 2),
        "total_utility": round(total_utility, 2),
        "remaining_budget": round(budget - spent, 2),
        "remaining": round(budget - spent, 2),
        "efficiency": efficiency,
        "greedy_utility": round(greedy_utility, 2),
        "goal_progress": round(goal_progress, 1),
        "goal_status": goal_status,
        "goal_covered": round(goal_covered, 2),
        "dream_goal_achieved": dream_goal_achieved,
        "badges": badges,
        "badge": primary_badge,
        "message": f"Budget optimized successfully! Achieved {efficiency}% efficiency."
    }