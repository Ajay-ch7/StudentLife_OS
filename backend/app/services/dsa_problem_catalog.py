"""LeetCode practice problems per topic, used to build a plan for each job application."""
from app.services.dsa_role_requirements import match_role_tab

PROBLEMS: list[dict[str, str]] = [
    {"title": "Two Sum", "title_slug": "two-sum", "topic": "Arrays & Hashing", "difficulty": "Easy"},
    {"title": "Group Anagrams", "title_slug": "group-anagrams", "topic": "Arrays & Hashing", "difficulty": "Medium"},
    {"title": "Product of Array Except Self", "title_slug": "product-of-array-except-self", "topic": "Arrays & Hashing", "difficulty": "Medium"},
    {"title": "Container With Most Water", "title_slug": "container-with-most-water", "topic": "Two Pointers", "difficulty": "Medium"},
    {"title": "3Sum", "title_slug": "3sum", "topic": "Two Pointers", "difficulty": "Medium"},
    {"title": "Binary Tree Level Order Traversal", "title_slug": "binary-tree-level-order-traversal", "topic": "Trees", "difficulty": "Medium"},
    {"title": "Validate Binary Search Tree", "title_slug": "validate-binary-search-tree", "topic": "Trees", "difficulty": "Medium"},
    {"title": "Number of Islands", "title_slug": "number-of-islands", "topic": "Graphs", "difficulty": "Medium"},
    {"title": "Course Schedule", "title_slug": "course-schedule", "topic": "Graphs", "difficulty": "Medium"},
    {"title": "Coin Change", "title_slug": "coin-change", "topic": "Dynamic Programming", "difficulty": "Medium"},
    {"title": "Longest Increasing Subsequence", "title_slug": "longest-increasing-subsequence", "topic": "Dynamic Programming", "difficulty": "Medium"},
    {"title": "LRU Cache", "title_slug": "lru-cache", "topic": "Design / Linked List", "difficulty": "Medium"},
    {"title": "Merge Two Sorted Lists", "title_slug": "merge-two-sorted-lists", "topic": "Design / Linked List", "difficulty": "Easy"},
    {"title": "Valid Palindrome", "title_slug": "valid-palindrome", "topic": "Strings", "difficulty": "Easy"},
    {"title": "Longest Common Prefix", "title_slug": "longest-common-prefix", "topic": "Strings", "difficulty": "Easy"},
    {"title": "Longest Substring Without Repeating Characters", "title_slug": "longest-substring-without-repeating-characters", "topic": "Sliding Window", "difficulty": "Medium"},
    {"title": "Minimum Window Substring", "title_slug": "minimum-window-substring", "topic": "Sliding Window", "difficulty": "Hard"},
    {"title": "Rotate Image", "title_slug": "rotate-image", "topic": "Math & Linear Algebra", "difficulty": "Medium"},
    {"title": "Pow(x, n)", "title_slug": "powx-n", "topic": "Math & Linear Algebra", "difficulty": "Medium"},
    {"title": "Combine Two Tables", "title_slug": "combine-two-tables", "topic": "SQL & Databases", "difficulty": "Easy"},
    {"title": "Department Highest Salary", "title_slug": "department-highest-salary", "topic": "SQL & Databases", "difficulty": "Medium"},
    {"title": "Find Median from Data Stream", "title_slug": "find-median-from-data-stream", "topic": "Statistics & Math", "difficulty": "Hard"},
]


def plan_for_role(role_title: str) -> list[dict[str, str]]:
    """Problems covering the topics the matched role requires."""
    _, _, required_topics = match_role_tab(role_title)
    topics = {item["topic"] for item in required_topics}
    return [problem for problem in PROBLEMS if problem["topic"] in topics]
