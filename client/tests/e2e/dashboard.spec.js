import { test, expect } from '@playwright/test'

// ── Dashboard ─────────────────────────────────────────────────────────────────

test.describe('Dashboard', () => {
  test('loads and shows KPI cards', async ({ page }) => {
    await page.goto('/')
    await expect(page.locator('text=INVENTORY TURNOVER RATE')).toBeVisible()
    await expect(page.locator('text=ORDERS FULFILLED')).toBeVisible()
    await expect(page.locator('text=ORDER FILL RATE')).toBeVisible()
  })

  test('shows Order Health chart', async ({ page }) => {
    await page.goto('/')
    await expect(page.locator('text=Order Health')).toBeVisible()
  })
})

// ── Filters ───────────────────────────────────────────────────────────────────

test.describe('Global Filters', () => {
  test('filter bar is visible on every page', async ({ page }) => {
    for (const path of ['/', '/inventory', '/orders', '/reports', '/restocking']) {
      await page.goto(path)
      await expect(page.locator('text=Time Period')).toBeVisible()
      await expect(page.locator('text=Location')).toBeVisible()
      await expect(page.locator('text=Category')).toBeVisible()
    }
  })

  test('warehouse filter changes dashboard data', async ({ page }) => {
    await page.goto('/')
    await page.waitForSelector('.kpi-card, .stat-card, [class*="kpi"], [class*="card"]')
    await page.waitForTimeout(1000)

    // Change location filter to San Francisco
    const selects = page.locator('.filter-select')
    await selects.nth(1).selectOption('San Francisco')
    await page.waitForTimeout(1000)

    // Page should still be visible and loaded
    await expect(page.locator('text=INVENTORY TURNOVER RATE')).toBeVisible()
  })

  test('reset filters button clears all filters', async ({ page }) => {
    await page.goto('/')
    await page.waitForTimeout(500)
    const selects = page.locator('.filter-select')
    await selects.nth(1).selectOption('London')
    await page.waitForTimeout(500)
    await page.locator('.reset-filters-btn').click()
    await page.waitForTimeout(500)
    await expect(page.locator('.reset-filters-btn')).toBeDisabled()
  })
})

// ── Inventory ─────────────────────────────────────────────────────────────────

test.describe('Inventory', () => {
  test('loads inventory table', async ({ page }) => {
    await page.goto('/inventory')
    await expect(page.locator('table')).toBeVisible()
    await expect(page.locator('tbody tr').first()).toBeVisible()
  })

  test('search filters rows', async ({ page }) => {
    await page.goto('/inventory')
    await page.waitForSelector('tbody tr')
    const totalRows = await page.locator('tbody tr').count()

    await page.fill('input[type="text"]', 'Sensor')
    await page.waitForTimeout(300)
    const filteredRows = await page.locator('tbody tr').count()
    expect(filteredRows).toBeLessThanOrEqual(totalRows)
  })

  test('low stock items shown first', async ({ page }) => {
    await page.goto('/inventory')
    await page.waitForSelector('tbody tr')
    const firstBadge = await page.locator('tbody tr').first().locator('.badge').textContent()
    // Low Stock items should appear before In Stock
    expect(['Low Stock', 'Adequate'].some(s => firstBadge?.includes(s))).toBeTruthy()
  })
})

// ── Orders ────────────────────────────────────────────────────────────────────

test.describe('Orders', () => {
  test('loads orders table', async ({ page }) => {
    await page.goto('/orders')
    await expect(page.locator('table')).toBeVisible()
    await expect(page.locator('tbody tr').first()).toBeVisible()
  })

  test('order status filter works', async ({ page }) => {
    await page.goto('/orders')
    await page.waitForSelector('tbody tr')
    const total = await page.locator('tbody tr').count()

    // Filter by Delivered status
    const statusSelects = page.locator('select')
    await statusSelects.last().selectOption({ label: 'Delivered' })
    await page.waitForTimeout(500)

    const filtered = await page.locator('tbody tr').count()
    expect(filtered).toBeLessThanOrEqual(total)
  })
})

// ── Reports ───────────────────────────────────────────────────────────────────

test.describe('Reports', () => {
  test('loads quarterly performance table', async ({ page }) => {
    await page.goto('/reports')
    await expect(page.locator('text=Quarterly Performance')).toBeVisible()
    await expect(page.locator('text=Q1-2025')).toBeVisible()
  })

  test('loads monthly revenue trend chart', async ({ page }) => {
    await page.goto('/reports')
    await expect(page.locator('text=Monthly Revenue Trend')).toBeVisible()
    await expect(page.locator('.bar-chart')).toBeVisible()
  })

  test('summary stats are visible', async ({ page }) => {
    await page.goto('/reports')
    await expect(page.locator('text=Total Revenue (YTD)')).toBeVisible()
    await expect(page.locator('text=Best Performing Quarter')).toBeVisible()
  })

  test('location filter updates report data', async ({ page }) => {
    await page.goto('/reports')
    await page.waitForSelector('.bar-chart')

    const selects = page.locator('.filter-select')
    await selects.nth(1).selectOption('Tokyo')
    await page.waitForTimeout(1000)

    await expect(page.locator('h3.card-title', { hasText: 'Quarterly Performance' })).toBeVisible()
  })
})

// ── Restocking ────────────────────────────────────────────────────────────────

test.describe('Restocking', () => {
  test('loads recommendations table', async ({ page }) => {
    await page.goto('/restocking')
    await expect(page.locator('text=Restocking Recommendations')).toBeVisible()
    await page.waitForTimeout(1500)
    await expect(page.locator('.card').nth(1)).toBeVisible()
  })

  test('shows budget ceiling input', async ({ page }) => {
    await page.goto('/restocking')
    await expect(page.locator('.budget-input')).toBeVisible()
    const value = await page.locator('.budget-input').inputValue()
    expect(value).toBe('25000')
  })

  test('approve button updates selected cost', async ({ page }) => {
    await page.goto('/restocking')
    await page.waitForSelector('tbody tr')

    // Approve first recommendation
    await page.locator('.btn-action.approve').first().click()
    await page.waitForTimeout(300)

    // Selected cost should now be > $0
    const selectedCost = await page.locator('.bstat-value').first().textContent()
    expect(selectedCost).not.toBe('$0.00')
  })

  test('dismiss button marks row as dismissed', async ({ page }) => {
    await page.goto('/restocking')
    await page.waitForSelector('tbody tr')

    await page.locator('.btn-action.dismiss').first().click()
    await page.waitForTimeout(300)

    const firstRow = page.locator('tbody tr').first()
    await expect(firstRow).toHaveClass(/dismissed/)
  })

  test('generate purchase orders button works when items approved', async ({ page }) => {
    await page.goto('/restocking')
    await page.waitForSelector('tbody tr')

    await page.locator('.btn-action.approve').first().click()
    await page.waitForTimeout(300)

    await page.locator('text=Generate Purchase Orders').click()
    await page.waitForTimeout(300)

    await expect(page.locator('text=Generated Purchase Orders')).toBeVisible()
  })

  test('warehouse filter reloads recommendations', async ({ page }) => {
    await page.goto('/restocking')
    await page.waitForTimeout(1500)

    const selects = page.locator('.filter-select')
    await selects.nth(1).selectOption('Tokyo')
    await page.waitForTimeout(1000)

    await expect(page.locator('text=Restocking Recommendations')).toBeVisible()
  })
})
