# Contributing to TradeQuant

Thank you for your interest in contributing! 🎉

## Getting Started

1. **Fork** the repository
2. **Clone** your fork: `git clone https://github.com/YOUR_USERNAME/tradequant.git`
3. **Create a branch**: `git checkout -b feature/your-feature-name`
4. **Make your changes**
5. **Commit**: `git commit -m "feat: add your feature"`
6. **Push**: `git push origin feature/your-feature-name`
7. **Open a Pull Request**

## Commit Message Convention

Use [Conventional Commits](https://www.conventionalcommits.org/):

```
feat:     new feature
fix:      bug fix
docs:     documentation change
refactor: code refactoring
test:     adding tests
chore:    maintenance
```

## Development Setup

```bash
# Install backend deps
pip install -r requirements.txt

# Install frontend deps
cd frontend && npm install

# Run in dev mode
python start.py
```

## Code Style

- **Python**: Follow PEP 8, use type hints
- **TypeScript**: Use strict mode, avoid `any`
- **Run tests before submitting**: `python scripts/test_setup.py`

## Areas to Contribute

- 🤖 New ML models or features
- 📊 Additional chart types or indicators
- 🔌 New broker integrations
- 🧪 More test coverage
- 📚 Documentation improvements
- 🐛 Bug fixes

## ⚠️ Important

- **Never commit `.env` files or API keys**
- **Never commit trained model files** (`.pkl`, `.h5`, `.pt`)
- **Always test in PAPER mode first**

## Questions?

Open an [issue](https://github.com/YOUR_USERNAME/tradequant/issues) for bugs or feature requests.
