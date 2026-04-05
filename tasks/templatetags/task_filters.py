"""Custom template filters for formatting task questions."""
import re

from django import template
from django.utils.html import escape
from django.utils.safestring import mark_safe

register = template.Library()


@register.filter
def format_question(value):
    """Format question text with options as a vertical list.

    Splits the question text at 'Варианты ответов:' and renders
    each option on a separate line with proper numbering.
    All text is escaped to prevent XSS attacks.
    """
    if not value:
        return ''

    # Split into question body and options
    parts = value.split('Варианты ответов:')
    if len(parts) == 1:
        escaped = escape(value)
        return mark_safe(escaped.replace('\n', '<br>'))

    question_body = escape(parts[0].strip())
    options_text = parts[1].strip()

    # Parse options (format: "1) text\n2) text\n...")
    options = re.findall(r'(\d+)\)\s*(.+)', options_text)

    # Build HTML with escaped content
    html = f'<p class="mb-3">{question_body}</p>'
    html += '<div class="options-list">'
    for num, opt_text in options:
        escaped_opt = escape(opt_text)
        html += f'<div class="option-item mb-2 ps-3">'
        html += f'<strong>{escape(num)}.</strong> {escaped_opt}'
        html += f'</div>'
    html += '</div>'

    return mark_safe(html)


@register.filter
def get_question_options(value):
    """Extract numbered options from a question.

    Returns a list of (number, text) tuples if the question has
    numbered options like '1) ...\\n2) ...\\n3) ...\\n4) ...'.
    Returns an empty list if no options are found.
    """
    if not value:
        return []

    # Try to find numbered options
    options = re.findall(r'(\d+)\)\s*(.+)', value)
    return [(num, opt) for num, opt in options]


@register.filter
def get_question_text(value):
    """Extract just the question stem, without numbered options.

    Returns the question text before any '1) ...' pattern.
    """
    if not value:
        return ''

    # Split on the first occurrence of a numbered option
    parts = re.split(r'\n\s*1\)\s', value, maxsplit=1)
    if len(parts) > 1:
        return parts[0].strip()
    # Fallback: remove 'Варианты ответов:' line if present
    text = re.sub(r'Варианты\s+ответов:\s*', '', value)
    return text.strip()
