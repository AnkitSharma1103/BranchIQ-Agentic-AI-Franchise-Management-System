import { Scissors, UtensilsCrossed, Coffee, Hammer, ShoppingBag, Dumbbell, GraduationCap, Store } from 'lucide-react'

const COMMON_LABELS = {
  customers: 'Customers', customer: 'Customer', inventory: 'Products', inventoryItem: 'Product', sales: 'Sales',
  appointments: 'Appointments', staff: 'Staff', staffMember: 'Staff member', catalog: 'Services',
  appointment: 'Appointment', appointmentItem: 'Service', item: 'Service / product', sale: 'Sale', activity: 'Visits', history: 'Purchase history',
}

const COMMON_EXAMPLES = {
  businessName: 'Your business name', businessEmail: 'hello@example.com', offerings: 'Add your services or products',
  customerName: 'Customer name', inventoryName: 'Product name', category: 'General',
}

// Each type shares the same tenant-safe records while changing the language and fields shown in its workflows.
export const BUSINESS_TYPES = {
  salon: { label: 'Salon & Spa', icon: Scissors, categories: ['Hair Salon', 'Beauty Parlour', 'Spa & Wellness', 'Unisex Salon'],
    labels: { ...COMMON_LABELS, appointments: 'Appointments', staff: 'Stylists', staffMember: 'Stylist', catalog: 'Services', inventory: 'Products', inventoryItem: 'Product', item: 'Service / product' },
    examples: { ...COMMON_EXAMPLES, businessName: 'Royal Salon', businessEmail: 'hello@royalsalon.in', offerings: 'Haircut, Facial, Bridal makeup, Spa', customerName: 'Priya Sharma', inventoryName: 'Keratin Hair Mask 500ml', category: 'Hair Care' } },
  restaurant: { label: 'Restaurant', icon: UtensilsCrossed, categories: ['Fine Dining', 'Casual Dining', 'Quick Service', 'Cloud Kitchen'],
    labels: { ...COMMON_LABELS, appointments: 'Orders', appointment: 'Order', appointmentItem: 'Order item', staff: 'Kitchen Staff', staffMember: 'Team member', catalog: 'Menu', inventory: 'Ingredients', inventoryItem: 'Ingredient', item: 'Menu item', activity: 'Orders', history: 'Order history' },
    examples: { ...COMMON_EXAMPLES, businessName: 'Spice Garden Restaurant', businessEmail: 'hello@spicegarden.in', offerings: 'Thali, Biryani, Family meal, Catering', customerName: 'Aarav Sharma', inventoryName: 'Basmati rice', category: 'Ingredients' } },
  cafe: { label: 'Cafe', icon: Coffee, categories: ['Coffee Shop', 'Bakery Cafe', 'Tea House'],
    labels: { ...COMMON_LABELS, appointments: 'Orders', appointment: 'Order', appointmentItem: 'Menu item', staff: 'Baristas', staffMember: 'Barista', catalog: 'Menu', inventory: 'Supplies', inventoryItem: 'Supply', item: 'Menu item', activity: 'Orders', history: 'Order history' },
    examples: { ...COMMON_EXAMPLES, businessName: 'Bean & Crumb Cafe', businessEmail: 'hello@beanandcrumb.in', offerings: 'Coffee, Sandwiches, Pastries, Tea', customerName: 'Aarav Sharma', inventoryName: 'Coffee beans', category: 'Beverages' } },
  hardware: { label: 'Hardware Store', icon: Hammer, categories: ['Building Materials', 'Tools & Equipment', 'Plumbing & Electrical'],
    labels: { ...COMMON_LABELS, appointments: 'Purchases', appointment: 'Purchase', appointmentItem: 'Product', staff: 'Store staff', staffMember: 'Staff member', catalog: 'Products', inventory: 'Stock', inventoryItem: 'Stock item', item: 'Product', activity: 'Purchases', history: 'Purchase history' },
    examples: { ...COMMON_EXAMPLES, businessName: 'City Hardware', businessEmail: 'sales@cityhardware.in', offerings: 'Tools, Paint, Plumbing, Building materials', customerName: 'Aarav Sharma', inventoryName: 'Power Drill', category: 'Tools' } },
  retail: { label: 'Retail Store', icon: ShoppingBag, categories: ['Clothing', 'Grocery', 'Electronics', 'General Store'],
    labels: { ...COMMON_LABELS, appointments: 'Orders', appointment: 'Order', appointmentItem: 'Product', staff: 'Store staff', staffMember: 'Staff member', catalog: 'Products', inventory: 'Inventory', inventoryItem: 'Product', item: 'Product', activity: 'Orders', history: 'Order history' },
    examples: { ...COMMON_EXAMPLES, businessName: 'Everyday Market', businessEmail: 'hello@everydaymarket.in', offerings: 'Clothing, Grocery, Electronics, Home goods', customerName: 'Aarav Sharma', inventoryName: 'Cotton Kurta', category: 'Apparel' } },
  fitness: { label: 'Fitness & Gym', icon: Dumbbell, categories: ['Gym', 'Yoga Studio', 'CrossFit', 'Personal Training'],
    labels: { ...COMMON_LABELS, customers: 'Members', customer: 'Member', appointments: 'Sessions', appointment: 'Session', appointmentItem: 'Session type', staff: 'Trainers', staffMember: 'Trainer', catalog: 'Membership plans', inventory: 'Equipment', inventoryItem: 'Equipment item', item: 'Membership plan', sale: 'Membership payment', sales: 'Membership payments', activity: 'Membership payments', history: 'Membership history' },
    examples: { ...COMMON_EXAMPLES, businessName: 'Peak Fitness Gym', businessEmail: 'hello@peakfitness.in', offerings: 'Monthly memberships, Personal training, Yoga classes', customerName: 'Aarav Sharma', inventoryName: 'Treadmill', category: 'Cardio equipment' },
    customerFields: [
      { name: 'membershipPlan', label: 'Membership plan', type: 'select', options: ['Monthly', 'Quarterly', 'Annual'].map((v) => ({ value: v, label: v })), optional: true },
      { name: 'membershipMonths', label: 'Membership duration (months)', type: 'number', min: 1, int: true, optional: true },
      { name: 'trainerPreference', label: 'Personal trainer', type: 'select', options: [{ value: 'yes', label: 'With trainer' }, { value: 'no', label: 'Without trainer' }], optional: true },
    ],
    saleFields: [
      { name: 'durationMonths', label: 'Membership duration (months)', type: 'number', min: 1, int: true, placeholder: '1' },
      { name: 'trainerOption', label: 'Personal trainer', type: 'select', options: [{ value: 'yes', label: 'With trainer' }, { value: 'no', label: 'Without trainer' }] },
    ],
    trainerMonthlyFee: 2500 },
  education: { label: 'Education & Coaching', icon: GraduationCap, categories: ['Coaching Centre', 'Tuition', 'Skill Training'],
    labels: { ...COMMON_LABELS, customers: 'Students', customer: 'Student', appointments: 'Classes', appointment: 'Class', appointmentItem: 'Class / course', staff: 'Instructors', staffMember: 'Instructor', catalog: 'Courses', inventory: 'Books & materials', inventoryItem: 'Book or material', item: 'Course / book', sales: 'Enrollments & sales', activity: 'Enrollments', history: 'Enrollment history' },
    examples: { ...COMMON_EXAMPLES, businessName: 'BrightPath Academy', businessEmail: 'hello@brightpath.in', offerings: 'Mathematics, Science, Coding, Test preparation', customerName: 'Aarav Sharma', inventoryName: 'Algebra Foundations', category: 'Textbooks' },
    customerFields: [
      { name: 'grade', label: 'Grade / level', placeholder: 'Class 8 or Beginner', optional: true },
      { name: 'guardianName', label: 'Parent / guardian name', placeholder: 'Anita Sharma', optional: true },
      { name: 'guardianPhone', label: 'Parent / guardian phone', type: 'tel', placeholder: '+91 98765 43210', optional: true },
    ] },
  other: { label: 'Other', icon: Store, categories: ['Other'],
    labels: { ...COMMON_LABELS, appointments: 'Bookings', appointment: 'Booking', appointmentItem: 'Offering', staff: 'Staff', staffMember: 'Staff member', catalog: 'Offerings' },
    examples: { ...COMMON_EXAMPLES } },
}

export const typeLabel = (key) => BUSINESS_TYPES[key]?.label ?? 'Business'
