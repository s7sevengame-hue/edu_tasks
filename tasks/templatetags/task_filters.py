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
