from typing import Any

from django import template

from apps.core.chatter.panel import build_panel

register = template.Library()


@register.inclusion_tag("core/chatter/panel.html", takes_context=True)
def chatter(context: Any, target: Any) -> dict[str, Any]:
    """Khối trao đổi, người theo dõi, file và nhật ký của một đối tượng."""
    return build_panel(target, context["request"].user) | {"csrf_token": context.get("csrf_token")}
