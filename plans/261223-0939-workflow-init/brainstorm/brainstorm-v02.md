# Brainstorm v02

- Generated: `2026-12-23T03:05:40+00:00`
- Source: `brainstorm`
## Topic

- Dựng lại WinMain CMMS thành web app tự viết

## Session Summary

- Tự viết web app mới, không dùng Odoo; làm toàn bộ tính năng theo thứ tự P1 đến P4; không có bản sao lưu DB nên xuất dữ liệu qua tài khoản admin; giữ nguyên ZZTEST, không thử thêm trên site cũ. Đặc tả: docs/project-spec.md. Công nghệ chốt ở /stack.

## Architecture Direction

- Favor additive changes and reuse existing workflow artifacts.
- Keep plan-status as the only progress source of truth.

## Dependencies

- Decision handoff must be current before /plan.
- Readiness must pass before /cook.

## Test Strategy

- Document unit/integration/regression coverage and any UI validation before implementation.

## Decision Checkpoints

- Problem statement refined
- Chosen direction clarified
- Acceptance criteria drafted
- Risks and trade-offs captured
