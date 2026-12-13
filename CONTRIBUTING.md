# Contributing to Docker Mastery

Thank you for considering contributing! This is a personal knowledge base, but corrections and improvements are welcome.

## 🐛 Reporting Issues

- **Typos/Grammar** — Open an issue or PR
- **Technical Errors** — Please include:
  - Module/section reference
  - Expected vs actual behavior
  - Docker version / environment
- **Missing Content** — Suggest additions with rationale

## 🔧 Making Changes

### Documentation
1. Edit the relevant `.md` file in `docs/` or `cheatsheets/`
2. Follow existing formatting and style
3. Keep examples working and tested
4. Update table of contents if adding sections

### Examples
1. Add new examples in `examples/NN-name/`
2. Include:
   - `README.md` with explanation
   - Working `Dockerfile` and source code
   - `docker-compose.yml` if applicable
   - Build/run instructions
3. Test before submitting:
   ```bash
   cd examples/NN-name
   docker build -t test .
   docker run --rm test
   ```

### Code Style
- **Markdown**: Use GitHub-flavored markdown
- **Dockerfile**: Follow [hadolint](https://github.com/hadolint/hadolint) rules
- **YAML**: 2-space indentation, no tabs
- **Shell**: POSIX-compatible, use `shellcheck`

## ✅ Pull Request Checklist

- [ ] Changes are focused and atomic
- [ ] Documentation updated if behavior changes
- [ ] Examples tested and working
- [ ] No secrets or sensitive data
- [ ] Links work (relative paths preferred)
- [ ] Spell-checked

## 📋 Content Guidelines

### Mental Models First
Every concept should start with a visual/mental model before syntax.

### Production Patterns
Show the "right way" first, then explain why alternatives are problematic.

### Gotchas Included
Document common pitfalls and how to avoid them.

### Verification Steps
Include commands to verify the concept works.

## 🏷️ Versioning

This project uses semantic versioning for major structural changes:
- **Major** — Restructure, new modules
- **Minor** — New examples, significant content additions
- **Patch** — Typos, fixes, small improvements

## 📜 License

By contributing, you agree your contributions will be licensed under the MIT License.

---

**Questions?** Open an issue for discussion before large changes.