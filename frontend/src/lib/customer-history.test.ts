import assert from 'node:assert/strict'
import test from 'node:test'

import {
  parseCustomerHistory,
  parseCustomerSearchResults,
  parseVehicleHistory,
} from './customer-history'

test('parseCustomerSearchResults returns typed customer results', () => {
  const payload = parseCustomerSearchResults([
    {
      id: 'customer-1',
      full_name: 'Алексей Смирнов',
      phone: '+79990000000',
      notes: 'Постоянный клиент',
      vehicles: [
        {
          id: 'vehicle-1',
          customer_id: 'customer-1',
          plate_number: 'A123AA123',
          brand: 'Toyota',
          model: 'Camry',
          year: 2018,
        },
      ],
    },
  ])

  assert.equal(payload.length, 1)
  assert.equal(payload[0]?.vehicles[0]?.plate_number, 'A123AA123')
})

test('parseCustomerSearchResults throws on malformed vehicles payload', () => {
  assert.throws(
    () =>
      parseCustomerSearchResults([
        {
          id: 'customer-1',
          full_name: 'Алексей Смирнов',
          phone: '+79990000000',
          notes: null,
          vehicles: [{ id: 'vehicle-1', plate_number: 'A123AA123' }],
        },
      ]),
    /некорректный список клиентов/i,
  )
})

test('parseCustomerHistory returns typed history payload', () => {
  const payload = parseCustomerHistory({
    customer: {
      id: 'customer-1',
      full_name: 'Алексей Смирнов',
      phone: '+799****0000',
      notes: null,
      vehicles: [],
    },
    completed_tasks: [
      {
        id: 'task-1',
        master_id: 'master-1',
        title: 'Замена масла',
        description: 'ТО',
        status: 'completed',
        work_date: '2026-05-21',
        client_name: 'Алексей Смирнов',
        vehicle_plate: 'A123AA123',
        client_phone: '+799****0000',
        master: {
          id: 'master-1',
          full_name: 'Иван Петров',
          telegram_user_id: '1001',
          is_active: true,
          dismissal_date: '2026-05-22',
        },
      },
    ],
  })

  assert.equal(payload.completed_tasks[0]?.master?.full_name, 'Иван Петров')
  assert.equal(payload.completed_tasks[0]?.master?.dismissal_date, '2026-05-22')
})

test('parseCustomerHistory accepts completed task without assigned master', () => {
  const payload = parseCustomerHistory({
    customer: {
      id: 'customer-1',
      full_name: 'Алексей Смирнов',
      phone: '+799****0000',
      notes: null,
      vehicles: [],
    },
    completed_tasks: [
      {
        id: 'task-1',
        master_id: null,
        title: 'Замена масла',
        description: 'ТО',
        status: 'completed',
        work_date: '2026-05-21',
        client_name: 'Алексей Смирнов',
        vehicle_plate: 'A123AA123',
        client_phone: '+799****0000',
        master: null,
      },
    ],
  })

  assert.equal(payload.completed_tasks[0]?.master_id, null)
  assert.equal(payload.completed_tasks[0]?.master, null)
})

test('parseVehicleHistory returns typed vehicle history payload', () => {
  const payload = parseVehicleHistory({
    vehicle: {
      id: 'vehicle-1',
      customer_id: 'customer-1',
      plate_number: 'A123AA123',
      brand: 'Toyota',
      model: 'Camry',
      year: 2018,
    },
    customer: {
      id: 'customer-1',
      full_name: 'Алексей Смирнов',
      phone: '+79990000000',
      notes: null,
      vehicles: [],
    },
    completed_tasks: [],
  })

  assert.equal(payload.vehicle.plate_number, 'A123AA123')
  assert.equal(payload.customer?.full_name, 'Алексей Смирнов')
})

test('parseVehicleHistory throws on malformed task payload', () => {
  assert.throws(
    () =>
      parseVehicleHistory({
        vehicle: {
          id: 'vehicle-1',
          customer_id: 'customer-1',
          plate_number: 'A123AA123',
          brand: 'Toyota',
          model: 'Camry',
          year: 2018,
        },
        customer: null,
        completed_tasks: [{ id: 'task-1', title: 'Замена масла' }],
      }),
    /некорректную историю автомобиля/i,
  )
})
