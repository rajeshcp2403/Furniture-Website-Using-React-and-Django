import { Component, useEffect, useRef, useState } from 'react'
import { BrowserRouter, NavLink, Route, Routes } from 'react-router-dom'
import {
  ArrowRight, Bot, Heart, Menu, Plus, Search, ShoppingBag, Sparkles,
  Upload, User, X, Paperclip,
} from 'lucide-react'
import { api } from './api'

const demoProducts = [
  { id: '1', name: 'Aster Lounge Chair', category: { name: 'Living room' }, price: '24900', material: 'Oak & woven fabric', stock_quantity: 8, image: 'https://images.unsplash.com/photo-1567538096630-e0c55bd6374c?auto=format&fit=crop&w=900&q=85' },
  { id: '2', name: 'Linea Dining Table', category: { name: 'Dining' }, price: '48900', material: 'Solid walnut', stock_quantity: 5, image: 'https://images.unsplash.com/photo-1577140917170-285929fb55b7?auto=format&fit=crop&w=900&q=85' },
  { id: '3', name: 'Solace Modular Sofa', category: { name: 'Living room' }, price: '68900', material: 'Bouclé & teak', stock_quantity: 4, image: 'https://images.unsplash.com/photo-1555041469-a586c61ea9bc?auto=format&fit=crop&w=900&q=85' },
  { id: '4', name: 'Noma Bedside Table', category: { name: 'Bedroom' }, price: '16900', material: 'Ash wood', stock_quantity: 11, image: 'https://images.unsplash.com/photo-1538688423619-a81d3f23454b?auto=format&fit=crop&w=900&q=85' },
]

class FrontendErrorBoundary extends Component {
  constructor(props) {
    super(props)
    this.state = { failed: false }
  }

  static getDerivedStateFromError() {
    return { failed: true }
  }

  componentDidCatch(error) {
    console.error('Frontend render error:', error)
  }

  render() {
    if (this.state.failed) {
      return (
        <main style={{ minHeight: '100vh', display: 'grid', placeItems: 'center', padding: '24px', textAlign: 'center' }}>
          <div>
            <h1 style={{ fontFamily: 'Plus Jakarta Sans, sans-serif', fontWeight: 800, fontSize: '42px', letterSpacing: '-0.04em' }}>furno</h1>
            <p>The page could not be rendered. Refresh and try again.</p>
            <button className="checkout-button" onClick={() => window.location.reload()}>Refresh page</button>
          </div>
        </main>
      )
    }
    return this.props.children
  }
}

function money(value) {
  return new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 }).format(Number(value))
}

function Header({ cartCount, openAuth, openCart }) {
  const [menuOpen, setMenuOpen] = useState(false)
  const user = JSON.parse(localStorage.getItem('user') || 'null')
  const displayName = user?.display_name || user?.first_name || ''
  return (
    <>
      <div className="announcement-bar">
        <Sparkles size={12} />
        <span>NEW SEASON, NEW SPACE.</span>
        <strong>FREE DELIVERY ON ORDERS ABOVE ₹25,000</strong>
      </div>
      <header className="header">
        <button className="icon-button menu-button" onClick={() => setMenuOpen(true)} aria-label="Open menu"><Menu /></button>
        <NavLink className="brand" to="/">furno<Sparkles className="brand-spark" size={16} /></NavLink>
        <nav className="desktop-nav">
          <NavLink to="/shop">Shop</NavLink><NavLink to="/shop?category=Living">Living</NavLink>
          <NavLink to="/shop?category=Dining">Dining</NavLink><NavLink to="/shop?category=Bedroom">Bedroom</NavLink>
        </nav>
        <div className="header-actions">
          <NavLink className="assistant-link" to="/assistant"><Sparkles size={16} /> Design assistant</NavLink>
          {displayName && <span className="welcome-user">Welcome, {displayName}</span>}
          <button className="icon-button" onClick={openAuth} aria-label={displayName ? `Account for ${displayName}` : 'Account'}><User /></button>
          <button className="icon-button cart-button" onClick={openCart} aria-label="Cart"><ShoppingBag /><b>{cartCount}</b></button>
        </div>
        {menuOpen && <div className="mobile-menu">
          <button className="icon-button" onClick={() => setMenuOpen(false)}><X /></button>
          <NavLink to="/" onClick={() => setMenuOpen(false)}>Home</NavLink>
          <NavLink to="/shop" onClick={() => setMenuOpen(false)}>Shop all</NavLink>
          <NavLink to="/assistant" onClick={() => setMenuOpen(false)}>AI design assistant</NavLink>
        </div>}
      </header>
    </>
  )
}

function ProductCard({ product, addToCart }) {
  const [liked, setLiked] = useState(false)
  const image = product.images?.[0]?.image || product.image
  return <article className="product-card">
    <div className="product-image">
      {image ? <img src={image} alt={product.name} /> : <div className="image-placeholder">FURNO</div>}
      <button className={`heart-button ${liked ? 'active' : ''}`} onClick={() => setLiked(!liked)} aria-label="Save"><Heart fill={liked ? 'currentColor' : 'none'} /></button>
      <button className="quick-add" onClick={() => addToCart(product)}>Quick add <Plus /></button>
    </div>
    <div className="product-meta"><div><p>{product.category?.name || 'Furniture'}</p><h3>{product.name}</h3></div><strong>{money(product.price)}</strong></div>
  </article>
}

function Home({ addToCart }) {
  const [products, setProducts] = useState(demoProducts)
  useEffect(() => {
    api.get('/api/catalog/products/').then(({ data }) => {
      const items = data.results || data
      if (items?.length) setProducts(items)
    }).catch(() => {})
  }, [])
  return <main>
    <section className="hero-section">
      <div className="hero-copy">
        <p className="eyebrow hero-eyebrow"><Sparkles size={14} /> Your home&apos;s plus one for 2026</p>
        <h1>New year.<br />New <span>space.</span></h1>
        <p>Considered furniture, honest materials, and timeless forms for every room you call home.</p>
        <NavLink className="primary-button" to="/shop">Explore the collection <ArrowRight /></NavLink>
      </div>
      <div className="hero-image">
        <img src="https://images.unsplash.com/photo-1618221195710-dd6b41faaea6?auto=format&fit=crop&w=1400&q=88" alt="Warm modern living room" />
        <div className="hero-seal" aria-hidden="true">
          <Sparkles size={16} />
          <span>LIMITED<br />2026 EDIT</span>
        </div>
        <div className="hero-product-card"><span>Featured</span><strong>Sienna Lounge Chair</strong><b>{money(32900)}</b></div>
      </div>
    </section>
    <section className="category-strip">
      {['Living room', 'Dining', 'Bedroom', 'Workspace'].map((name, index) =>
        <NavLink to={`/shop?category=${encodeURIComponent(name)}`} key={name}><span>0{index + 1}</span><strong>{name}</strong><ArrowRight /></NavLink>)}
    </section>
    <section className="product-section">
      <div className="section-heading"><div><p className="eyebrow">New & noteworthy</p><h2>Made to stay</h2></div><NavLink to="/shop">View all <ArrowRight /></NavLink></div>
      <div className="product-grid">{products.slice(0, 4).map(product => <ProductCard key={product.id} product={product} addToCart={addToCart} />)}</div>
    </section>
  </main>
}

function Shop({ addToCart }) {
  const [products, setProducts] = useState(demoProducts)
  const [query, setQuery] = useState('')
  useEffect(() => {
    api.get('/api/catalog/products/', { params: query ? { search: query } : {} })
      .then(({ data }) => setProducts(data.results || data))
      .catch(() => setProducts(demoProducts))
  }, [query])
  return <main className="shop-page">
    <div className="shop-heading"><p className="eyebrow">All collections</p><h1>Furniture for every room</h1></div>
    <div className="shop-toolbar"><label className="search-box"><Search /><input value={query} onChange={e => setQuery(e.target.value)} placeholder="Search furniture" /></label><span>{products.length} pieces</span></div>
    <div className="product-grid shop-grid">{(products.length ? products : demoProducts).map(product => <ProductCard key={product.id} product={product} addToCart={addToCart} />)}</div>
  </main>
}

function HitlActionCard({ action, sessionId, onApproved, onRejected, onLoginRequired }) {
  const payload = action.payload || {}
  const variants = payload.variants || []
  const [selectedVariantId, setSelectedVariantId] = useState(action.variant || '')
  const [quantity, setQuantity] = useState(action.quantity || 1)
  const [working, setWorking] = useState(false)
  const [error, setError] = useState('')

  const selectedVariant = variants.find((item) => String(item.id) === String(selectedVariantId))
  const unitPrice = Number(selectedVariant?.unit_price ?? payload.unit_price ?? payload.price ?? 0)
  const maxStock = selectedVariant?.stock_quantity ?? payload.stock_quantity ?? 20
  const totalPrice = unitPrice * Math.max(1, Number(quantity) || 1)
  const isPending = action.status === 'pending'

  async function approve() {
    if (!localStorage.getItem('access')) {
      onLoginRequired?.()
      return
    }
    setWorking(true)
    setError('')
    try {
      const { data } = await api.post(`/api/assistant/actions/${action.id}/approve/`, {
        ...(sessionId ? { session_id: sessionId } : {}),
        quantity: Math.max(1, Number(quantity) || 1),
        variant_id: selectedVariantId ? Number(selectedVariantId) : null,
      })
      onApproved(data.action, data.cart_item)
    } catch (err) {
      if (err.response?.status === 401) {
        onLoginRequired?.()
      } else {
        const responseData = err.response?.data
        const fieldMsg =
          responseData && typeof responseData === 'object'
            ? Object.values(responseData).flat().find((item) => typeof item === 'string')
            : null
        setError(responseData?.detail || fieldMsg || 'Could not approve this action.')
      }
    } finally {
      setWorking(false)
    }
  }

  async function reject() {
    setWorking(true)
    setError('')
    try {
      const { data } = await api.post(`/api/assistant/actions/${action.id}/reject/`, {
        ...(sessionId ? { session_id: sessionId } : {}),
      })
      onRejected(data.action)
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not reject this action.')
    } finally {
      setWorking(false)
    }
  }

  return (
    <div className={`hitl-card hitl-card--${action.status}`}>
      <div className="hitl-card-head">
        <span className="hitl-badge">
          {isPending
            ? 'Human approval required'
            : action.status === 'approved'
              ? 'Approved'
              : 'Rejected'}
        </span>
        <small>{payload.category}</small>
      </div>
      <strong>{payload.product_name || 'Selected product'}</strong>
      <p className="hitl-reason">{action.reason || payload.summary}</p>
      {isPending ? (
        <>
          <div className="hitl-controls">
            {variants.length > 0 && (
              <label>
                Finish
                <select
                  value={selectedVariantId}
                  onChange={(e) => setSelectedVariantId(e.target.value)}
                  disabled={working}
                >
                  <option value="">Standard ({money(payload.price)})</option>
                  {variants.map((variant) => (
                    <option key={variant.id} value={variant.id}>
                      {variant.name} ({money(variant.unit_price)})
                    </option>
                  ))}
                </select>
              </label>
            )}
            <label>
              Quantity
              <input
                type="number"
                min={1}
                max={Math.max(1, maxStock)}
                value={quantity}
                onChange={(e) => setQuantity(e.target.value)}
                disabled={working}
              />
            </label>
            <div className="hitl-total">
              <span>Total</span>
              <b>{money(totalPrice)}</b>
            </div>
          </div>
          <p className="hitl-note">
            Only adds to your bag. No order or payment will be placed until you confirm at checkout.
          </p>
          {error && <p className="form-error">{error}</p>}
          <div className="hitl-card-actions">
            <button type="button" className="secondary-button" onClick={reject} disabled={working}>
              Reject
            </button>
            <button type="button" className="hitl-approve-btn" onClick={approve} disabled={working}>
              {working ? 'Working...' : 'Approve & add to bag'}
            </button>
          </div>
        </>
      ) : (
        <p className="hitl-decided">
          {action.status === 'approved'
            ? payload.summary || 'Added to your bag after your confirmation.'
            : 'Cancelled. Nothing was added to your bag.'}
        </p>
      )}
    </div>
  )
}

function AssistantText({
  text,
  suggestedProducts = [],
  pendingActions = [],
  sessionId,
  onRequestAction,
  onActionApproved,
  onActionRejected,
  onLoginRequired,
}) {
  const cleaned = String(text)
    .replace(/^#{1,3}\s*/gm, '')
    .replace(/\*\*/g, '')
    .replace(/^\s*[-•]\s*/gm, '')
    .replace(/\r/g, '')
    .trim()
  const lines = cleaned.split('\n').map((line) => line.trim()).filter(Boolean)
  const isSection = (line) =>
    /^(BEST MATCH|DESIGNER TIP|SIMILAR OPTIONS|YOUR PRODUCT PICK|HUMAN APPROVAL REQUIRED)$/i.test(line)
  return (
    <div className="assistant-copy">
      {lines.map((line, index) =>
        isSection(line)
          ? <h3 key={index}>{line.toLowerCase().replace(/\b\w/g, (letter) => letter.toUpperCase())}</h3>
          : /^(Price|Material|Dimensions):/i.test(line)
            ? <p className="assistant-detail" key={index}>{line}</p>
            : <p key={index}>{line.replace(/^\d+\.\s*/, '')}</p>
      )}
      {pendingActions.length > 0 && (
        <div className="hitl-action-list">
          {pendingActions.map((action) => (
            <HitlActionCard
              key={action.id}
              action={action}
              sessionId={sessionId}
              onApproved={onActionApproved}
              onRejected={onActionRejected}
              onLoginRequired={onLoginRequired}
            />
          ))}
        </div>
      )}
      {suggestedProducts.length > 0 && (
        <div className="assistant-products">
          {suggestedProducts.slice(0, 3).map((product) => (
            <article className="assistant-product" key={product.id}>
              <div>
                <span>{product.category}</span>
                <strong>{product.name}</strong>
                <b>{money(product.price)}</b>
              </div>
              <NavLink to={`/shop/${product.slug}`}>View product <ArrowRight /></NavLink>
              <button type="button" onClick={() => onRequestAction(product)}>Review & add to bag</button>
            </article>
          ))}
        </div>
      )}
    </div>
  )
}

function Assistant({ onApprovedCartAction, onLoginRequired }) {
  const [messages, setMessages] = useState([{ role: 'assistant', content: 'Hello. I’m your furniture design assistant. Upload a room photo or PDF, or tell me what you’re looking for.', pendingActions: [] }])
  const [question, setQuestion] = useState('')
  const [image, setImage] = useState(null)
  const [document, setDocument] = useState(null)
  const [busy, setBusy] = useState(false)
  const [sessionId, setSessionId] = useState(null)
  const bottomRef = useRef(null)
  useEffect(() => {
    try {
      bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
    } catch {
      // Scroll is decorative; chat remains usable if it fails.
    }
  }, [messages])

  async function send() {
    if ((!question.trim() && !image && !document) || busy) return
    const userMessage = question.trim() || (image ? 'Please analyse this furniture image.' : `Please review ${document?.name}`)
    setMessages(current => [...current, { role: 'user', content: userMessage }])
    setBusy(true)
    const form = new FormData()
    form.append('question', question)
    if (sessionId) form.append('session_id', sessionId)
    if (image) form.append('image', image)
    if (document) form.append('document', document)
    try {
      if (image || document) {
        const { data } = await api.post('/api/assistant/chat/', form)
        setSessionId(data.session_id)
        setMessages(current => [
          ...current,
          {
            role: 'assistant',
            content: data.answer,
            suggestedProducts: data.suggested_products || [],
            pendingActions: data.pending_actions || [],
          },
        ])
      } else {
        setMessages(current => [
          ...current,
          { role: 'assistant', content: '', suggestedProducts: [], pendingActions: [], streaming: true },
        ])
        try {
          const access = localStorage.getItem('access')
          const headers = { 'Content-Type': 'application/json' }
          if (access) headers.Authorization = `Bearer ${access}`
          const response = await fetch(
            `${api.defaults.baseURL}/api/assistant/stream/`,
            {
              method: 'POST',
              headers,
              body: JSON.stringify({
                question,
                ...(sessionId ? { session_id: sessionId } : {}),
              }),
            }
          )
          if (!response.ok) throw new Error(`Stream failed: ${response.status}`)

          const reader = response.body?.getReader()
          if (!reader) throw new Error('Streaming is not supported')

          const decoder = new TextDecoder()
          let buffer = ''
          let streamedAnswer = ''
          let streamedProducts = []
          while (true) {
            const { done, value } = await reader.read()
            if (done) break
            buffer += decoder.decode(value, { stream: true })
            const events = buffer.split('\n\n')
            buffer = events.pop() || ''
            for (const event of events) {
              const line = event.split('\n').find((item) => item.startsWith('data: '))
              if (!line) continue
              const payload = JSON.parse(line.slice(6))
              if (payload.type === 'delta') {
                streamedAnswer += payload.text
                setMessages(current => current.map((message, index) =>
                  index === current.length - 1
                    ? { ...message, content: streamedAnswer }
                    : message
                ))
              } else if (payload.type === 'done') {
                streamedProducts = payload.suggested_products || []
                const streamedActions = payload.pending_actions || []
                if (payload.session_id) setSessionId(payload.session_id)
                setMessages(current => current.map((message, index) =>
                  index === current.length - 1
                    ? {
                        ...message,
                        suggestedProducts: streamedProducts,
                        pendingActions: streamedActions,
                        streaming: false,
                      }
                    : message
                ))
              }
            }
          }
        } catch (streamError) {
          console.warn('Assistant stream unavailable; using standard response:', streamError)
          const { data } = await api.post('/api/assistant/chat/', {
            question,
            ...(sessionId ? { session_id: sessionId } : {}),
          })
          setSessionId(data.session_id)
          setMessages(current => current.map((message, index) =>
            index === current.length - 1
              ? {
                  role: 'assistant',
                  content: data.answer,
                  suggestedProducts: data.suggested_products || [],
                  pendingActions: data.pending_actions || [],
                  streaming: false,
                }
              : message
          ))
        }
      }
    } catch (error) {
      const responseData = error.response?.data
      const firstFieldError =
        responseData && typeof responseData === 'object'
          ? Object.values(responseData).flat().find((item) => typeof item === 'string')
          : null
      const message =
        responseData?.detail || firstFieldError || 'The assistant is unavailable right now.'
      setMessages(current => {
        if (current[current.length - 1]?.streaming) {
          return current.map((item, index) =>
            index === current.length - 1
              ? { role: 'assistant', content: message, streaming: false }
              : item
          )
        }
        return [...current, { role: 'assistant', content: message }]
      })
    } finally {
      setQuestion(''); setImage(null); setDocument(null); setBusy(false)
    }
  }

  async function requestProductAction(messageIndex, product) {
    try {
      const { data } = await api.post('/api/assistant/actions/', {
        ...(sessionId ? { session_id: sessionId } : {}),
        product_id: product.id,
        quantity: 1,
      })
      if (data.session_id) setSessionId(data.session_id)
      setMessages(current => current.map((msg, idx) =>
        idx === messageIndex
          ? { ...msg, pendingActions: [...(msg.pendingActions || []), data.action] }
          : msg
      ))
    } catch {
      setMessages(current => [
        ...current,
        { role: 'assistant', content: 'Could not prepare the approval card for this product. Please try again.', pendingActions: [] },
      ])
    }
  }

  function updateActionInMessage(messageIndex, updatedAction) {
    setMessages(current => current.map((msg, idx) =>
      idx === messageIndex
        ? {
            ...msg,
            pendingActions: (msg.pendingActions || []).map((item) =>
              item.id === updatedAction.id ? updatedAction : item
            ),
          }
        : msg
    ))
  }

  function handleActionApproved(messageIndex, updatedAction, cartItem) {
    updateActionInMessage(messageIndex, updatedAction)
    onApprovedCartAction?.(updatedAction, cartItem)
  }

  return <main className="assistant-page">
    <aside className="assistant-aside">
      <div className="assistant-brand"><Bot /><div><b>Furno AI</b><span>Furniture specialist</span></div></div>
      <div className="assistant-prompts"><p>Try asking</p>
        <button onClick={() => setQuestion('How should I choose a dining table for a small apartment?')}>Small dining room ideas</button>
        <button onClick={() => setQuestion('Which sofa material is best for a home with pets?')}>Pet-friendly sofa materials</button>
        <button onClick={() => setQuestion('What colours work with walnut furniture?')}>Walnut colour pairings</button>
        <button onClick={() => setQuestion('Add 1 sofa to my cart')}>Add a sofa to bag (HITL)</button>
      </div>
    </aside>
    <section className="chat-panel">
      <div className="chat-heading"><div><span className="online-dot" />Furno design assistant</div><small>Furniture & interiors only</small></div>
      <div className="messages">
        {messages.map((message, index) =>
          <div className={`message ${message.role}`} key={index}>
            {message.role === 'assistant' && <span className="bot-avatar"><Bot /></span>}
            {message.role === 'assistant'
              ? <AssistantText
                  text={message.content}
                  suggestedProducts={message.suggestedProducts || []}
                  pendingActions={message.pendingActions || []}
                  sessionId={sessionId}
                  onRequestAction={(product) => requestProductAction(index, product)}
                  onActionApproved={(action, cartItem) => handleActionApproved(index, action, cartItem)}
                  onActionRejected={(action) => updateActionInMessage(index, action)}
                  onLoginRequired={onLoginRequired}
                />
              : <p>{message.content}</p>}
          </div>
        )}
        {busy && <div className="message assistant"><span className="bot-avatar"><Bot /></span><p className="typing"><i /><i /><i /></p></div>}
        <div ref={bottomRef} />
      </div>
      <div className="chat-composer">
        {(image || document) && <div className="attachment-chip"><Paperclip /> {image?.name || document?.name}<button onClick={() => { setImage(null); setDocument(null) }}><X /></button></div>}
        <textarea value={question} onChange={e => setQuestion(e.target.value)} onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send() } }} placeholder="Ask about furniture, materials, dimensions or room design…" />
        <div className="composer-actions">
          <label className="upload-button" title="Upload image"><Upload /><input type="file" accept="image/*" onChange={e => setImage(e.target.files?.[0] || null)} /></label>
          <label className="upload-button" title="Upload PDF or text"><Paperclip /><input type="file" accept=".pdf,.txt" onChange={e => setDocument(e.target.files?.[0] || null)} /></label>
          <button className="send-button" onClick={send} disabled={busy}>Send <ArrowRight /></button>
        </div>
      </div>
    </section>
  </main>
}

function CartDrawer({ open, close, items, setItems }) {
  const subtotal = items.reduce((sum, item) => sum + Number(item.price) * item.quantity, 0)
  function change(id, delta) { setItems(current => current.map(item => item.id === id ? { ...item, quantity: Math.max(1, item.quantity + delta) } : item)) }
  if (!open) return null
  return <div className="drawer-backdrop" onMouseDown={close}><aside className="cart-drawer" onMouseDown={e => e.stopPropagation()}>
    <div className="drawer-heading"><h2>Your bag</h2><button className="icon-button" onClick={close}><X /></button></div>
    <div className="cart-items">{items.length ? items.map(item => <div className="cart-item" key={item.id}>
      <img src={item.image || item.images?.[0]?.image} alt={item.name} /><div><h3>{item.name}</h3><p>{money(item.price)}</p><div className="quantity"><button onClick={() => change(item.id, -1)}>−</button><span>{item.quantity}</span><button onClick={() => change(item.id, 1)}>+</button></div></div>
    </div>) : <div className="empty-cart"><ShoppingBag /><h3>Your bag is empty</h3><p>Discover pieces designed to last.</p></div>}</div>
    {items.length > 0 && <div className="cart-footer"><div><span>Subtotal</span><strong>{money(subtotal)}</strong></div><button className="checkout-button" onClick={() => {
      close()
      if (!localStorage.getItem('access')) {
        window.dispatchEvent(new CustomEvent('furno:login-required'))
        return
      }
      window.location.href = '/checkout'
    }}>Checkout <ArrowRight /></button></div>}
  </aside></div>
}

function AuthModal({ open, close, initialMode = 'login', onRegistered }) {
  const [mode, setMode] = useState(initialMode)
  const [step, setStep] = useState('credentials')
  const [form, setForm] = useState({ email: '', password: '', confirmPassword: '', otp: '' })
  const [error, setError] = useState('')
  useEffect(() => {
    if (open) {
      setMode(initialMode)
      setStep('credentials')
      setForm({ email: '', password: '', confirmPassword: '', otp: '' })
      setError('')
    }
  }, [open, initialMode])
  if (!open) return null

  async function resendOtp() {
    setError('')
    try {
      await api.post('/api/auth/login/resend/', {
        email: form.email,
        purpose: mode === 'register'
          ? 'registration'
          : mode === 'forgot'
            ? 'password_reset'
            : 'login',
      })
      setError('A new OTP has been sent.')
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not resend the OTP.')
    }
  }

  async function submit(e) {
    e.preventDefault(); setError('')
    try {
      if (step === 'reset') {
        if (form.password !== form.confirmPassword) {
          setError('Passwords do not match.')
          return
        }
        await api.post('/api/auth/login/reset/', {
          email: form.email,
          password: form.password,
          confirm_password: form.confirmPassword,
        })
        setError('Password updated successfully. Please sign in.')
        setMode('login')
        setStep('credentials')
        setForm({ email: form.email, password: '', confirmPassword: '', otp: '' })
      } else if (step === 'otp') {
        const purpose = mode === 'register'
          ? 'registration'
          : mode === 'forgot'
            ? 'password_reset'
            : 'login'
        const { data } = await api.post('/api/auth/login/verify/', { email: form.email, otp: form.otp, purpose })
        if (mode === 'register' && data.registered) {
          close()
          onRegistered?.(data.email)
        } else if (mode === 'forgot' && data.password_reset_verified) {
          setStep('reset')
        } else {
          localStorage.setItem('access', data.access); localStorage.setItem('refresh', data.refresh); localStorage.setItem('user', JSON.stringify(data.user)); close()
        }
      } else if (mode === 'register') {
        if (form.password !== form.confirmPassword) {
          setError('Passwords do not match.')
          return
        }
        const { data } = await api.post('/api/auth/register/', {
          email: form.email,
          password: form.password,
          confirm_password: form.confirmPassword,
        })
        setStep('otp')
        if (data?.email) setForm(current => ({ ...current, email: data.email }))
      } else if (mode === 'forgot') {
        await api.post('/api/auth/login/forgot/', { email: form.email })
        setStep('otp')
      } else {
        const { data } = await api.post('/api/auth/login/', {
          email: form.email,
          password: form.password,
        })
        localStorage.setItem('access', data.access)
        localStorage.setItem('refresh', data.refresh)
        localStorage.setItem('user', JSON.stringify(data.user))
        close()
      }
    } catch (err) {
      const data = err.response?.data
      let message = 'Please check your details.'
      if (typeof data?.detail === 'string') message = data.detail
      else if (data && typeof data === 'object') {
        const values = Object.values(data).flat()
        const first = values.find(value => typeof value === 'string')
        if (first) message = first
      } else if (!err.response) {
        message = 'Unable to reach the server. Make sure Django is running on 127.0.0.1:8000.'
      }
      setError(message)
    }
  }
  return <div className="modal-backdrop" onMouseDown={close}><div className="auth-modal" onMouseDown={e => e.stopPropagation()}>
    <button className="icon-button modal-close" onClick={close}><X /></button>
    <p className="eyebrow">Furno account</p>
    <h2>{step === 'reset' ? 'Create a new password' : step === 'otp' ? 'Enter your OTP' : mode === 'register' ? 'Create an account' : mode === 'forgot' ? 'Reset your password' : 'Welcome back'}</h2>
    {step === 'otp'
      ? <p className="auth-note">Enter the 6-digit code sent to {form.email}.</p>
      : step === 'reset'
        ? <p className="auth-note">Choose a strong new password.</p>
        : <div className="auth-tabs"><button className={mode === 'login' ? 'active' : ''} onClick={() => setMode('login')}>Sign in</button><button className={mode === 'register' ? 'active' : ''} onClick={() => setMode('register')}>Register</button></div>}
    <form onSubmit={submit}>
      {step === 'credentials' && <>
        <label>Email<input type="email" value={form.email} onChange={e => setForm({ ...form, email: e.target.value })} required /></label>
        {mode !== 'forgot' && <label>Password<input type="password" value={form.password} onChange={e => setForm({ ...form, password: e.target.value })} required /></label>}
        {mode === 'register' && <label>Confirm password<input name="confirm_password" type="password" value={form.confirmPassword} onChange={e => setForm({ ...form, confirmPassword: e.target.value })} required /></label>}
        {mode === 'login' && <button type="button" className="resend-button" onClick={() => { setMode('forgot'); setStep('credentials'); setError('') }}>Forgot password?</button>}
      </>}
      {step === 'reset' && <>
        <label>New password<input type="password" value={form.password} onChange={e => setForm({ ...form, password: e.target.value })} required /></label>
        <label>Confirm new password<input type="password" value={form.confirmPassword} onChange={e => setForm({ ...form, confirmPassword: e.target.value })} required /></label>
      </>}
      {step === 'otp' && <><label>One-time code<input className="otp-input" value={form.otp} onChange={e => setForm({ ...form, otp: e.target.value.replace(/\D/g, '').slice(0, 6) })} required /></label><button type="button" className="resend-button" onClick={resendOtp}>Resend OTP</button></>}
      {error && <p className="form-error">{error}</p>}<button className="checkout-button" type="submit">{step === 'reset' ? 'Update password' : step === 'otp' ? 'Verify & continue' : mode === 'register' ? 'Send verification code' : mode === 'forgot' ? 'Send reset OTP' : 'Continue securely'} <ArrowRight /></button>
    </form>
  </div></div>
}

function ProductDetail({ addToCart }) {
  const [product, setProduct] = useState(null)
  const [orders, setOrders] = useState([])
  const [selectedOrder, setSelectedOrder] = useState('')
  const [review, setReview] = useState({ rating: 5, title: '', comment: '' })
  const [message, setMessage] = useState('')
  const slug = window.location.pathname.split('/').filter(Boolean).pop()

  useEffect(() => {
    api.get('/api/catalog/products/', { params: { search: slug } })
      .then(({ data }) => {
        const items = data.results || data
        const found = items.find((item) => item.slug === slug)
        setProduct(found || null)
      })
      .catch(() => setProduct(null))
    if (localStorage.getItem('access')) {
      api.get('/api/orders/')
        .then(({ data }) => setOrders(data.results || data))
        .catch(() => setOrders([]))
    }
  }, [slug])

  if (!product) {
    return <main className="shop-page"><div className="shop-heading"><p className="eyebrow">Furno</p><h1>Product not found</h1></div></main>
  }

  async function createReview(event) {
    event.preventDefault()
    setMessage('')
    try {
      await api.post('/api/catalog/reviews/', {
        product: product.id,
        order: selectedOrder,
        rating: review.rating,
        title: review.title,
        comment: review.comment,
      })
      setMessage('Your review has been published.')
      setReview({ rating: 5, title: '', comment: '' })
    } catch (error) {
      setMessage(error.response?.data?.detail || 'Only verified purchasers can review this product.')
    }
  }

  const image = product.images?.[0]?.image
  return (
    <main className="product-detail-page">
      <section className="product-detail">
        <div className="product-detail-image">{image ? <img src={image} alt={product.name} /> : <div className="image-placeholder">FURNO</div>}</div>
        <div className="product-detail-info">
          <p className="eyebrow">{product.category?.name}</p>
          <h1>{product.name}</h1>
          <div className="rating-summary"><span>{product.average_rating || 0} ★</span><small>{product.review_count || 0} reviews</small></div>
          <strong className="detail-price">{money(product.price)}</strong>
          <p>{product.description}</p>
          <button className="checkout-button" onClick={() => addToCart(product)}>Confirm & add to bag <ArrowRight /></button>
        </div>
      </section>
      <section className="reviews-section">
        <div className="section-heading"><div><p className="eyebrow">Customer reviews</p><h2>What people say</h2></div></div>
        <div className="reviews-layout">
          <div className="review-list">
            {(product.reviews || []).length
              ? product.reviews.map((item) => (
                  <article className="review-card" key={item.id}>
                    <div><strong>{item.user_name}</strong><span>{'★'.repeat(item.rating)}{'☆'.repeat(5 - item.rating)}</span></div>
                    <h3>{item.title}</h3><p>{item.comment}</p>
                  </article>
                ))
              : <p>No reviews yet. Be the first verified buyer to share yours.</p>}
          </div>
          {localStorage.getItem('access') ? (
            <form className="review-form" onSubmit={createReview}>
              <h3>Write a review</h3>
              <label>Order<select value={selectedOrder} onChange={(e) => setSelectedOrder(e.target.value)} required><option value="">Select order</option>{orders.map((order) => <option value={order.id} key={order.id}>{order.order_number}</option>)}</select></label>
              <label>Rating<select value={review.rating} onChange={(e) => setReview({ ...review, rating: Number(e.target.value) })}><option value="5">5 - Excellent</option><option value="4">4 - Very good</option><option value="3">3 - Good</option><option value="2">2 - Fair</option><option value="1">1 - Poor</option></select></label>
              <label>Title<input value={review.title} onChange={(e) => setReview({ ...review, title: e.target.value })} required /></label>
              <label>Review<textarea value={review.comment} onChange={(e) => setReview({ ...review, comment: e.target.value })} required /></label>
              {message && <p className="form-error">{message}</p>}
              <button className="checkout-button" type="submit">Publish review</button>
            </form>
          ) : <p className="review-login">Sign in after placing an order to write a verified review.</p>}
        </div>
      </section>
    </main>
  )
}

function Checkout() {
  const [done, setDone] = useState(false)
  const [error, setError] = useState('')
  const [reviewOpen, setReviewOpen] = useState(false)
  const [pendingDetails, setPendingDetails] = useState(null)
  const user = JSON.parse(localStorage.getItem('user') || 'null')
  useEffect(() => {
    if (!localStorage.getItem('access')) {
      window.location.href = '/?login=required'
    }
  }, [])
  async function submit(e) {
    e.preventDefault(); setError('')
    const form = new FormData(e.currentTarget)
    setPendingDetails(Object.fromEntries(form))
    setReviewOpen(true)
  }

  async function confirmOrder() {
    setError('')
    try {
      await api.post('/api/orders/checkout/', {
        ...pendingDetails,
        human_confirmed: true,
      })
      setReviewOpen(false)
      setDone(true)
    } catch (err) { setError(err.response?.data?.detail || err.response?.data?.cart || 'Checkout could not be completed.') }
  }
  if (done) return <main className="success-page"><div><Sparkles /><p className="eyebrow">Order confirmed</p><h1>Thank you for your order.</h1><p>A confirmation will be sent to your email.</p></div></main>
  if (reviewOpen) return (
    <main className="checkout-page">
      <section className="hitl-review">
        <p className="eyebrow">Human confirmation required</p>
        <h1>Review and confirm your order</h1>
        <dl>
          <div><dt>Recipient</dt><dd>{pendingDetails?.shipping_name}</dd></div>
          <div><dt>Email</dt><dd>{pendingDetails?.shipping_email}</dd></div>
          <div><dt>Phone</dt><dd>{pendingDetails?.shipping_phone}</dd></div>
          <div><dt>Delivery address</dt><dd>{pendingDetails?.shipping_address}, {pendingDetails?.shipping_city}, {pendingDetails?.shipping_postal_code}, {pendingDetails?.shipping_country}</dd></div>
        </dl>
        {error && <p className="form-error">{error}</p>}
        <div className="hitl-actions">
          <button type="button" className="secondary-button" onClick={() => setReviewOpen(false)}>Back and edit</button>
          <button type="button" className="checkout-button" onClick={confirmOrder}>Confirm and place order <ArrowRight /></button>
        </div>
      </section>
    </main>
  )
  return <main className="checkout-page"><form className="checkout-form" onSubmit={submit}>
    <p className="eyebrow">Secure checkout</p><h1>Delivery details</h1>
    <div className="form-grid"><label>Full name<input name="shipping_name" defaultValue={user?.display_name || `${user?.first_name || ''} ${user?.last_name || ''}`.trim()} required /></label><label>Email<input name="shipping_email" type="email" defaultValue={user?.email || ''} required /></label><label>Phone<input name="shipping_phone" defaultValue={user?.phone || ''} required /></label><label>City<input name="shipping_city" required /></label><label>Postal code<input name="shipping_postal_code" required /></label><label>Country<input name="shipping_country" required /></label></div>
    <label>Address<textarea name="shipping_address" required /></label>
    {error && <p className="form-error">{error}</p>}<button className="checkout-button" type="submit">Place order <ArrowRight /></button>
  </form></main>
}

function AppContent() {
  const [cart, setCart] = useState([])
  const [cartOpen, setCartOpen] = useState(false)
  const [authOpen, setAuthOpen] = useState(false)
  const [authInitialMode, setAuthInitialMode] = useState('login')
  const [toast, setToast] = useState('')
  const [authRefresh, setAuthRefresh] = useState(0)
  function addToCart(product) {
    setCart(current => current.some(item => item.id === product.id) ? current.map(item => item.id === product.id ? { ...item, quantity: item.quantity + 1 } : item) : [...current, { ...product, price: product.price, quantity: 1 }])
    setCartOpen(true)
    if (localStorage.getItem('access') && product.id) {
      api.post('/api/cart/cart-items/', {
        product: product.id,
        quantity: 1,
      }).catch(() => {})
    }
  }
  const count = cart.reduce((sum, item) => sum + item.quantity, 0)

  function openAuth(mode = 'login') {
    setAuthInitialMode(mode)
    setAuthOpen(true)
  }

  function handleRegistered(email) {
    setToast(`Registration complete for ${email}. Please sign in.`)
    setAuthInitialMode('login')
    window.setTimeout(() => setAuthOpen(true), 120)
  }

  function handleApprovedAssistantAction(action, cartItem) {
    const payload = action.payload || {}
    const productId = action.product || payload.product_id
    const qty = cartItem?.quantity || action.quantity || 1
    const price = payload.unit_price ?? payload.price ?? 0
    setCart((current) =>
      current.some((item) => item.id === productId)
        ? current.map((item) =>
            item.id === productId
              ? { ...item, quantity: qty, price }
              : item
          )
        : [
            ...current,
            {
              id: productId,
              name: payload.product_name,
              slug: payload.slug,
              category: payload.category,
              price,
              quantity: qty,
            },
          ]
    )
    setToast(payload.summary || 'Item added to your bag.')
    setCartOpen(true)
  }

  function handleAuthClose() {
    setAuthOpen(false)
    setAuthRefresh((value) => value + 1)
  }

  useEffect(() => {
    if (!toast) return
    const timer = window.setTimeout(() => setToast(''), 5000)
    return () => window.clearTimeout(timer)
  }, [toast])

  useEffect(() => {
    function loginRequired() {
      setAuthInitialMode('login')
      setAuthOpen(true)
    }
    window.addEventListener('furno:login-required', loginRequired)
    return () => window.removeEventListener('furno:login-required', loginRequired)
  }, [])

  return <BrowserRouter>
    <Header cartCount={count} openAuth={() => openAuth('login')} openCart={() => setCartOpen(true)} />
    <Routes>
      <Route path="/" element={<Home addToCart={addToCart} />} />
      <Route path="/shop" element={<Shop addToCart={addToCart} />} />
      <Route
        path="/assistant"
        element={
          <Assistant
            onApprovedCartAction={handleApprovedAssistantAction}
            onLoginRequired={() => {
              setToast('Sign in to approve and add this product to your bag.')
              openAuth('login')
            }}
          />
        }
      />
      <Route path="/shop/:slug" element={<ProductDetail addToCart={addToCart} />} />
      <Route path="/checkout" element={<Checkout />} />
    </Routes>
    <CartDrawer open={cartOpen} close={() => setCartOpen(false)} items={cart} setItems={setCart} />
    {toast && <div className="app-toast" role="status">{toast}</div>}
    <AuthModal
      open={authOpen}
      close={handleAuthClose}
      initialMode={authInitialMode}
      onRegistered={handleRegistered}
    />
  </BrowserRouter>
}

export default function App() {
  return (
    <FrontendErrorBoundary>
      <AppContent />
    </FrontendErrorBoundary>
  )
}
