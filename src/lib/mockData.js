export const MOCK_STATS = {
  totalLeadsDiscovered: 12,
  averageLeadScore: 46,
  highPriorityLeads: 3,
  emailsGenerated: 4
};

export const MOCK_VELOCITY = [
  {"date": "2026-05-30", "emails": 0},
  {"date": "2026-05-31", "emails": 1},
  {"date": "2026-06-01", "emails": 2},
  {"date": "2026-06-02", "emails": 1},
  {"date": "2026-06-03", "emails": 3},
  {"date": "2026-06-04", "emails": 2},
  {"date": "2026-06-05", "emails": 4},
  {"date": "2026-06-06", "emails": 2},
  {"date": "2026-06-07", "emails": 5},
  {"date": "2026-06-08", "emails": 1},
  {"date": "2026-06-09", "emails": 2},
  {"date": "2026-06-10", "emails": 3},
  {"date": "2026-06-11", "emails": 2},
  {"date": "2026-06-12", "emails": 4},
  {"date": "2026-06-13", "emails": 5},
  {"date": "2026-06-14", "emails": 3},
  {"date": "2026-06-15", "emails": 1},
  {"date": "2026-06-16", "emails": 2},
  {"date": "2026-06-17", "emails": 4},
  {"date": "2026-06-18", "emails": 3},
  {"date": "2026-06-19", "emails": 5},
  {"date": "2026-06-20", "emails": 4},
  {"date": "2026-06-21", "emails": 2},
  {"date": "2026-06-22", "emails": 3},
  {"date": "2026-06-23", "emails": 5},
  {"date": "2026-06-24", "emails": 4},
  {"date": "2026-06-25", "emails": 2},
  {"date": "2026-06-26", "emails": 4},
  {"date": "2026-06-27", "emails": 3},
  {"date": "2026-06-28", "emails": 5}
];

export const MOCK_MASS = [
  {"category": "Restaurants", "discovered": 3, "scored": 3, "contacted": 1, "converted": 0},
  {"category": "Roofers", "discovered": 2, "scored": 2, "contacted": 1, "converted": 0},
  {"category": "Plumbers", "discovered": 2, "scored": 2, "contacted": 0, "converted": 0},
  {"category": "Dentists", "discovered": 1, "scored": 1, "contacted": 1, "converted": 1},
  {"category": "Electricians", "discovered": 1, "scored": 1, "contacted": 0, "converted": 0},
  {"category": "Lawyers", "discovered": 1, "scored": 1, "contacted": 0, "converted": 0},
  {"category": "Auto Repair", "discovered": 1, "scored": 1, "contacted": 0, "converted": 0},
  {"category": "Coffee Shops", "discovered": 1, "scored": 1, "contacted": 0, "converted": 0}
];

export const MOCK_LEADS_DATA = {
  leads: [
    {
      "id": "lead-001",
      "name": "Tandoori House Lahore",
      "city": "Lahore, Pakistan",
      "rating": 3.8,
      "review_count": 15,
      "score": 87,
      "signals": ["No Website", "Low Rating", "Low Reviews"],
      "phone": "+92-300-1234567",
      "email": null,
      "website": null,
      "address": "MM Alam Rd, Lahore",
      "social": {"facebook": true, "linkedin": false, "instagram": true, "yelp": false},
      "tech_stack": ["WordPress"],
      "scanName": "Restaurants · Lahore",
      "createdAt": "2026-06-28T10:00:00Z"
    },
    {
      "id": "lead-002",
      "name": "Windy City Roofing",
      "city": "Chicago, USA",
      "rating": 3.2,
      "review_count": 8,
      "score": 87,
      "signals": ["No Website", "Low Rating", "Low Reviews"],
      "phone": "+1-312-555-0192",
      "email": null,
      "website": null,
      "address": "123 N Michigan Ave, Chicago, IL",
      "social": {"facebook": false, "linkedin": false, "instagram": false, "yelp": true},
      "tech_stack": [],
      "scanName": "Roofers · Chicago",
      "createdAt": "2026-06-28T10:00:00Z"
    },
    {
      "id": "lead-003",
      "name": "Austin Affordable Plumbing",
      "city": "Austin, USA",
      "rating": 4.1,
      "review_count": 12,
      "score": 78,
      "signals": ["No Website", "Low Rating", "No Contact Form"],
      "phone": "+1-512-555-4433",
      "email": "info@austinaffordableplumbing.com",
      "website": null,
      "address": "456 Congress Ave, Austin, TX",
      "social": {"facebook": true, "linkedin": false, "instagram": false, "yelp": true},
      "tech_stack": [],
      "scanName": "Plumbers · Austin",
      "createdAt": "2026-06-28T10:00:00Z"
    },
    {
      "id": "lead-004",
      "name": "Smile Bright Dental",
      "city": "Houston, USA",
      "rating": 4.8,
      "review_count": 140,
      "score": 0,
      "signals": [],
      "phone": "+1-713-555-7788",
      "email": "contact@smilebrightdental.com",
      "website": "https://smilebrightdental.com",
      "address": "789 Main St, Houston, TX",
      "social": {"facebook": true, "linkedin": true, "instagram": true, "yelp": true},
      "tech_stack": ["React", "Google Analytics"],
      "scanName": "Dentists · Houston",
      "createdAt": "2026-06-28T10:00:00Z"
    },
    {
      "id": "lead-005",
      "name": "Houston Auto Care",
      "city": "Houston, USA",
      "rating": 3.9,
      "review_count": 15,
      "score": 47,
      "signals": ["Low Rating", "Low Reviews"],
      "phone": "+1-713-555-1122",
      "email": null,
      "website": "https://houstonautocare.com",
      "address": "321 Auto Ave, Houston, TX",
      "social": {"facebook": true, "linkedin": false, "instagram": false, "yelp": true},
      "tech_stack": ["Squarespace"],
      "scanName": "Auto Repair · Houston",
      "createdAt": "2026-06-28T10:00:00Z"
    },
    {
      "id": "lead-006",
      "name": "The Coffee Bean London",
      "city": "London, UK",
      "rating": 4.6,
      "review_count": 88,
      "score": 40,
      "signals": ["No Website"],
      "phone": "+44-20-7946-0958",
      "email": null,
      "website": null,
      "address": "10 Oxford St, London",
      "social": {"facebook": true, "linkedin": false, "instagram": true, "yelp": false},
      "tech_stack": [],
      "scanName": "Coffee Shops · London",
      "createdAt": "2026-06-28T10:00:00Z"
    },
    {
      "id": "lead-007",
      "name": "Dubai Fitness Hub",
      "city": "Dubai, UAE",
      "rating": 3.5,
      "review_count": 210,
      "score": 38,
      "signals": ["Low Rating", "No Contact Form"],
      "phone": "+971-4-123-4567",
      "email": "hello@dubaifitnesshub.ae",
      "website": "https://dubaifitnesshub.ae",
      "address": "Marina Walk, Dubai",
      "social": {"facebook": true, "linkedin": true, "instagram": true, "yelp": false},
      "tech_stack": ["Shopify"],
      "scanName": "Gyms · Dubai",
      "createdAt": "2026-06-28T10:00:00Z"
    },
    {
      "id": "lead-008",
      "name": "Toronto Legal Partners",
      "city": "Toronto, Canada",
      "rating": 4.9,
      "review_count": 55,
      "score": 13,
      "signals": ["No Contact Form"],
      "phone": "+1-416-555-8899",
      "email": "partners@torontolegal.ca",
      "website": "https://torontolegal.ca",
      "address": "Bay St, Toronto, ON",
      "social": {"facebook": false, "linkedin": true, "instagram": false, "yelp": false},
      "tech_stack": ["Wix"],
      "scanName": "Lawyers · Toronto",
      "createdAt": "2026-06-28T10:00:00Z"
    },
    {
      "id": "lead-009",
      "name": "Sydney Roof Masters",
      "city": "Sydney, Australia",
      "rating": 4.1,
      "review_count": 5,
      "score": 62,
      "signals": ["No Website", "Low Reviews"],
      "phone": "+61-2-5550-1122",
      "email": null,
      "website": null,
      "address": "George St, Sydney, NSW",
      "social": {"facebook": false, "linkedin": false, "instagram": false, "yelp": false},
      "tech_stack": [],
      "scanName": "Roofers · Sydney",
      "createdAt": "2026-06-28T10:00:00Z"
    },
    {
      "id": "lead-010",
      "name": "Lahore Electric Solutions",
      "city": "Lahore, Pakistan",
      "rating": 3.5,
      "review_count": 18,
      "score": 47,
      "signals": ["Low Rating", "Low Reviews"],
      "phone": "+92-321-7654321",
      "email": null,
      "website": "https://lahoreelectric.com",
      "address": "Gulberg III, Lahore",
      "social": {"facebook": true, "linkedin": false, "instagram": false, "yelp": false},
      "tech_stack": [],
      "scanName": "Electricians · Lahore",
      "createdAt": "2026-06-28T10:00:00Z"
    },
    {
      "id": "lead-011",
      "name": "Chicago Burger Joint",
      "city": "Chicago, USA",
      "rating": 4.2,
      "review_count": 310,
      "score": 0,
      "signals": [],
      "phone": "+1-312-555-5555",
      "email": "hello@chicagoburgerjoint.com",
      "website": "https://chicagoburgerjoint.com",
      "address": "Rush St, Chicago, IL",
      "social": {"facebook": true, "linkedin": false, "instagram": true, "yelp": true},
      "tech_stack": ["Webflow"],
      "scanName": "Restaurants · Chicago",
      "createdAt": "2026-06-28T10:00:00Z"
    },
    {
      "id": "lead-012",
      "name": "Dubai Auto Garage",
      "city": "Dubai, UAE",
      "rating": 4.5,
      "review_count": 100,
      "score": 53,
      "signals": ["No Website", "No Contact Form"],
      "phone": "+971-50-555-4444",
      "email": null,
      "website": null,
      "address": "Al Quoz, Dubai",
      "social": {"facebook": false, "linkedin": false, "instagram": false, "yelp": true},
      "tech_stack": [],
      "scanName": "Auto Repair · Dubai",
      "createdAt": "2026-06-28T10:00:00Z"
    }
  ],
  total: 12,
  page: 1,
  limit: 50
};

export const MOCK_LEAD_DETAIL = MOCK_LEADS_DATA.leads[0];

export const MOCK_RULES_DATA = {
  rules: [
    { "id": "rule_no_website", "name": "NO WEBSITE", "description": "Fires when a business has no website URL on record.", "type": "boolean", "defaultPoints": 40, "points": 40, "enabled": true },
    { "id": "rule_rating_sub_4", "name": "RATING < 4.0", "description": "Fires when average rating is below 4 stars.", "type": "boolean", "defaultPoints": 25, "points": 25, "enabled": true },
    { "id": "rule_low_reviews", "name": "LOW REVIEW COUNT", "description": "Fires when business has fewer than 10 reviews.", "type": "boolean", "defaultPoints": 22, "points": 22, "enabled": true },
    { "id": "rule_no_contact_form", "name": "NO CONTACT FORM", "description": "Fires when business has no clear contact form.", "type": "boolean", "defaultPoints": 13, "points": 13, "enabled": true }
  ]
};

export const MOCK_SUPPRESSION_DATA = {
  suppressions: [
    { "id": "sup-1", "business_name": "Fast Fix Plumbing", "city": "Austin, TX", "date_suppressed": "2026-06-28T14:30:00Z", "reason": "Already a client" },
    { "id": "sup-2", "business_name": "London Legal Associates", "city": "London, UK", "date_suppressed": "2026-06-29T09:15:00Z", "reason": "Competitor" },
    { "id": "sup-3", "business_name": "Old Town Cafe", "city": "Lahore, Pakistan", "date_suppressed": "2026-06-30T11:00:00Z", "reason": "Not interested" }
  ]
};

export const MOCK_EXPORTS_DATA = {
  exports: [
    { "id": "export-1", "date": "2026-06-25T10:00:00Z", "filters": "Score ≥ 75", "status": "READY", "rows": 12 },
    { "id": "export-2", "date": "2026-06-26T12:30:00Z", "filters": "All Scores", "status": "FAILED", "rows": 0 },
    { "id": "export-3", "date": "2026-06-27T14:00:00Z", "filters": "Restaurants", "status": "READY", "rows": 45 },
    { "id": "export-4", "date": "2026-06-28T09:00:00Z", "filters": "Plumbers · Austin", "status": "READY", "rows": 8 },
    { "id": "export-5", "date": "2026-06-29T16:45:00Z", "filters": "All · Score ≥ 50", "status": "READY", "rows": 5 },
    { "id": "export-6", "date": "2026-06-30T08:15:00Z", "filters": "Dentists · Houston", "status": "PENDING", "rows": 0 }
  ]
};

export const MOCK_SETTINGS_DATA = {
  account: {
    display_name: "Abdulmueez",
    email: "abdulmueez@example.com"
  },
  scan_defaults: {
    target_niche: "Restaurants",
    target_city: "Lahore",
    mock_data_mode: true,
    default_limit: "50",
    auto_enrich: true
  },
  outreach: {
    tone: "Professional",
    sender_name: "Abdulmueez",
    signature: "LeadMap User"
  }
};
