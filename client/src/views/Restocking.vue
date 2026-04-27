<template>
  <div class="restocking">
    <div class="page-header">
      <h2>Restocking Recommendations</h2>
      <p>Purchase order recommendations based on current stock levels and demand forecast</p>
    </div>

    <!-- Budget control -->
    <div class="card budget-card">
      <div class="budget-row">
        <div class="budget-input-group">
          <label class="budget-label">Budget Ceiling</label>
          <div class="budget-input-wrap">
            <span class="currency-symbol">$</span>
            <input
              v-model.number="budgetInput"
              type="number"
              min="0"
              step="1000"
              class="budget-input"
              placeholder="e.g. 25000"
              @change="loadRecommendations"
            />
          </div>
        </div>
        <div class="budget-stats">
          <div class="bstat" :class="{ over: selectedCost > effectiveBudget }">
            <span class="bstat-label">Selected Cost</span>
            <span class="bstat-value">${{ formatNumber(selectedCost) }}</span>
          </div>
          <div class="bstat">
            <span class="bstat-label">Budget Remaining</span>
            <span class="bstat-value" :class="remaining < 0 ? 'negative' : 'positive'">
              ${{ formatNumber(Math.abs(remaining)) }}
              <span v-if="remaining < 0" class="over-label">over</span>
            </span>
          </div>
          <div class="bstat">
            <span class="bstat-label">Approved Items</span>
            <span class="bstat-value">{{ approvedCount }}</span>
          </div>
        </div>
        <button
          class="btn btn-primary"
          :disabled="approvedCount === 0"
          @click="generateOrders"
        >
          Generate Purchase Orders
        </button>
      </div>
    </div>

    <div v-if="loading" class="loading">Loading recommendations...</div>
    <div v-else-if="error" class="error">{{ error }}</div>
    <div v-else>
      <!-- Recommendations table -->
      <div class="card">
        <div class="card-header">
          <h3 class="card-title">
            Recommendations
            <span class="count-badge">{{ visibleItems.length }}</span>
          </h3>
          <div class="table-actions">
            <button class="btn btn-sm btn-ghost" @click="approveAll">Approve All</button>
            <button class="btn btn-sm btn-ghost" @click="dismissAll">Dismiss All</button>
            <select v-model="filterStatus" class="filter-select-sm">
              <option value="all">All</option>
              <option value="pending">Pending</option>
              <option value="approved">Approved</option>
              <option value="dismissed">Dismissed</option>
            </select>
          </div>
        </div>
        <div class="table-container">
          <table>
            <thead>
              <tr>
                <th>Priority</th>
                <th>SKU</th>
                <th>Item Name</th>
                <th>Warehouse</th>
                <th>Current Stock</th>
                <th>Reorder Point</th>
                <th>Rec. Qty</th>
                <th>Unit Cost</th>
                <th>Est. Cost</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="item in visibleItems"
                :key="item.id"
                :class="['rec-row', item.action]"
              >
                <td>
                  <span :class="['badge', priorityClass(item.priority)]">
                    {{ item.priority }}
                  </span>
                </td>
                <td><strong>{{ item.sku }}</strong></td>
                <td>{{ item.name }}</td>
                <td>{{ item.warehouse }}</td>
                <td>
                  <span :class="item.quantity_on_hand === 0 ? 'stock-zero' : 'stock-low'">
                    {{ item.quantity_on_hand }}
                  </span>
                </td>
                <td>{{ item.reorder_point }}</td>
                <td><strong>{{ item.recommended_qty }}</strong></td>
                <td>${{ item.unit_cost.toFixed(2) }}</td>
                <td><strong>${{ formatNumber(item.estimated_cost) }}</strong></td>
                <td>
                  <div class="action-buttons">
                    <button
                      class="btn-action approve"
                      :class="{ active: item.action === 'approved' }"
                      @click="setAction(item, 'approved')"
                      title="Approve"
                    >✓</button>
                    <button
                      class="btn-action dismiss"
                      :class="{ active: item.action === 'dismissed' }"
                      @click="setAction(item, 'dismissed')"
                      title="Dismiss"
                    >✕</button>
                  </div>
                </td>
              </tr>
              <tr v-if="visibleItems.length === 0">
                <td colspan="10" class="empty-state">
                  {{ recommendations.length === 0
                    ? 'All items are adequately stocked for the selected filters.'
                    : 'No items match the current view filter.' }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- Generated orders confirmation -->
      <div v-if="generatedOrders.length > 0" class="card orders-card">
        <div class="card-header">
          <h3 class="card-title">Generated Purchase Orders</h3>
          <span class="badge success">{{ generatedOrders.length }} orders created</span>
        </div>
        <div class="table-container">
          <table>
            <thead>
              <tr>
                <th>SKU</th>
                <th>Item</th>
                <th>Warehouse</th>
                <th>Qty</th>
                <th>Total Cost</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="order in generatedOrders" :key="order.sku">
                <td><strong>{{ order.sku }}</strong></td>
                <td>{{ order.name }}</td>
                <td>{{ order.warehouse }}</td>
                <td>{{ order.qty }}</td>
                <td>${{ formatNumber(order.cost) }}</td>
                <td><span class="badge info">PO Created</span></td>
              </tr>
            </tbody>
          </table>
        </div>
        <div class="orders-total">
          Total committed: <strong>${{ formatNumber(generatedOrders.reduce((s, o) => s + o.cost, 0)) }}</strong>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, computed, watch, onMounted } from 'vue'
import { api } from '../api'
import { useFilters } from '../composables/useFilters'

export default {
  name: 'Restocking',
  setup() {
    const { selectedLocation, selectedCategory, getCurrentFilters } = useFilters()

    const loading = ref(true)
    const error = ref(null)
    const recommendations = ref([])
    const budgetInput = ref(25000)
    const filterStatus = ref('all')
    const generatedOrders = ref([])

    const effectiveBudget = computed(() => budgetInput.value || Infinity)

    const visibleItems = computed(() => {
      if (filterStatus.value === 'all') return recommendations.value
      return recommendations.value.filter(i => i.action === filterStatus.value)
    })

    const approvedItems = computed(() =>
      recommendations.value.filter(i => i.action === 'approved')
    )

    const approvedCount = computed(() => approvedItems.value.length)

    const selectedCost = computed(() =>
      approvedItems.value.reduce((sum, i) => sum + i.estimated_cost, 0)
    )

    const remaining = computed(() => effectiveBudget.value - selectedCost.value)

    async function loadRecommendations() {
      try {
        loading.value = true
        error.value = null
        generatedOrders.value = []
        const filters = getCurrentFilters()
        const data = await api.getRestockingRecommendations({
          warehouse: filters.warehouse,
          category: filters.category,
          budget: budgetInput.value || null
        })
        // Add reactive action field
        recommendations.value = data.map(item => ({ ...item, action: 'pending' }))
      } catch (err) {
        error.value = 'Failed to load recommendations: ' + err.message
      } finally {
        loading.value = false
      }
    }

    watch([selectedLocation, selectedCategory], loadRecommendations)
    onMounted(loadRecommendations)

    function setAction(item, action) {
      item.action = item.action === action ? 'pending' : action
    }

    function approveAll() {
      recommendations.value.forEach(i => { i.action = 'approved' })
    }

    function dismissAll() {
      recommendations.value.forEach(i => { i.action = 'dismissed' })
    }

    function generateOrders() {
      generatedOrders.value = approvedItems.value.map(i => ({
        sku: i.sku,
        name: i.name,
        warehouse: i.warehouse,
        qty: i.recommended_qty,
        cost: i.estimated_cost
      }))
      // Mark approved items as PO created
      approvedItems.value.forEach(i => { i.action = 'dismissed' })
    }

    function priorityClass(priority) {
      if (priority === 'critical') return 'danger'
      if (priority === 'high') return 'warning'
      return 'info'
    }

    function formatNumber(num) {
      if (num == null || isNaN(num)) return '0.00'
      return new Intl.NumberFormat('en-US', {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
      }).format(num)
    }

    return {
      loading, error,
      recommendations, visibleItems,
      budgetInput, effectiveBudget,
      filterStatus,
      approvedCount, selectedCost, remaining,
      generatedOrders,
      loadRecommendations,
      setAction, approveAll, dismissAll, generateOrders,
      priorityClass, formatNumber
    }
  }
}
</script>

<style scoped>
.restocking { padding: 0; }

.budget-card { margin-bottom: 1.25rem; }

.budget-row {
  display: flex;
  align-items: center;
  gap: 2rem;
  flex-wrap: wrap;
}

.budget-label {
  font-size: 0.75rem;
  font-weight: 600;
  color: #64748b;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  display: block;
  margin-bottom: 0.4rem;
}

.budget-input-wrap {
  display: flex;
  align-items: center;
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  background: white;
  overflow: hidden;
  width: 180px;
}

.currency-symbol {
  padding: 0 0.5rem 0 0.75rem;
  color: #64748b;
  font-weight: 600;
}

.budget-input {
  border: none;
  outline: none;
  padding: 0.5rem 0.75rem 0.5rem 0;
  font-size: 0.938rem;
  width: 100%;
  font-weight: 600;
}

.budget-stats {
  display: flex;
  gap: 2rem;
  flex: 1;
}

.bstat {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}

.bstat-label {
  font-size: 0.75rem;
  font-weight: 600;
  color: #64748b;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.bstat-value {
  font-size: 1.25rem;
  font-weight: 700;
  color: #0f172a;
}

.bstat-value.positive { color: #059669; }
.bstat-value.negative { color: #dc2626; }
.over-label { font-size: 0.75rem; margin-left: 0.25rem; }

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 1.25rem 1.5rem;
  border-bottom: 1px solid #e2e8f0;
}

.card-title {
  font-size: 1rem;
  font-weight: 600;
  color: #0f172a;
  margin: 0;
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.count-badge {
  background: #e2e8f0;
  color: #475569;
  font-size: 0.75rem;
  font-weight: 600;
  padding: 0.125rem 0.5rem;
  border-radius: 9999px;
}

.table-actions {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.filter-select-sm {
  padding: 0.35rem 0.75rem;
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  font-size: 0.813rem;
  color: #0f172a;
  background: white;
}

.btn {
  padding: 0.5rem 1rem;
  border-radius: 8px;
  font-size: 0.875rem;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s;
  border: none;
}

.btn-primary {
  background: #2563eb;
  color: white;
}
.btn-primary:hover:not(:disabled) { background: #1d4ed8; }
.btn-primary:disabled { opacity: 0.4; cursor: not-allowed; }

.btn-sm { padding: 0.35rem 0.75rem; font-size: 0.813rem; }
.btn-ghost {
  background: transparent;
  border: 1px solid #e2e8f0;
  color: #64748b;
}
.btn-ghost:hover { background: #f8fafc; color: #0f172a; }

/* Table rows */
.rec-row.approved { background: #f0fdf4; }
.rec-row.dismissed { background: #f8fafc; opacity: 0.55; }

.stock-zero { color: #dc2626; font-weight: 700; }
.stock-low  { color: #ea580c; font-weight: 600; }

.action-buttons { display: flex; gap: 0.375rem; }

.btn-action {
  width: 28px;
  height: 28px;
  border-radius: 6px;
  border: 1px solid #e2e8f0;
  background: white;
  font-size: 0.875rem;
  cursor: pointer;
  transition: all 0.15s;
  display: flex;
  align-items: center;
  justify-content: center;
}

.btn-action.approve:hover,
.btn-action.approve.active {
  background: #dcfce7;
  border-color: #86efac;
  color: #166534;
}

.btn-action.dismiss:hover,
.btn-action.dismiss.active {
  background: #fee2e2;
  border-color: #fca5a5;
  color: #991b1b;
}

.empty-state {
  text-align: center;
  color: #64748b;
  padding: 2rem;
}

.orders-card { margin-top: 1.25rem; }

.orders-total {
  padding: 1rem 1.5rem;
  text-align: right;
  font-size: 0.938rem;
  color: #64748b;
  border-top: 1px solid #e2e8f0;
}
</style>
