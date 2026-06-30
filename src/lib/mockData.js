export const MOCK_STATS = {
  emailsGenerated: 84,
  emailsCopied: 61,
  leadsSuppressed: 38,
  exportsCreated: 7
};

export const MOCK_VELOCITY = [
  {"date": "2025-06-01", "emails": 12},
  {"date": "2025-06-02", "emails": 15},
  {"date": "2025-06-03", "emails": 10},
  {"date": "2025-06-04", "emails": 22},
  {"date": "2025-06-05", "emails": 18},
  {"date": "2025-06-06", "emails": 30},
  {"date": "2025-06-07", "emails": 25},
];

export const MOCK_MASS = [
  {"category": "Restaurants", "discovered": 45, "scored": 32},
  {"category": "Roofing", "discovered": 67, "scored": 51},
  {"category": "Plumbers", "discovered": 54, "scored": 40},
  {"category": "Lawyers", "discovered": 23, "scored": 18},
];

export const MOCK_LEADS_DATA = {
  leads: [
    {
        "id": "lead-0",
        "name": "Acme Roofing Co.",
        "city": "Chicago, IL",
        "rating": 3.8,
        "review_count": 14,
        "phone": "+1-312-555-0192",
        "email": null,
        "website": null,
        "address": "123 N Michigan Ave, Chicago, IL 60601",
        "social": {"facebook": true, "linkedin": false, "instagram": false, "yelp": true},
        "tech_stack": [],
        "score": 87,
        "signals": ["No Website", "Low Rating", "Low Reviews"],
        "score_breakdown": [
            {"rule": "No Website", "points": 40},
            {"rule": "Rating < 4.0", "points": 25},
            {"rule": "Low Review Count", "points": 22},
        ],
    },
    {
        "id": "lead-1",
        "name": "Windy City Plumbers",
        "city": "Chicago, IL",
        "rating": 4.5,
        "review_count": 42,
        "phone": "+1-312-555-9988",
        "email": "info@windycityplumbers.com",
        "website": "https://windycityplumbers.com",
        "address": "456 W Randolph St, Chicago, IL 60606",
        "social": {"facebook": false, "linkedin": true, "instagram": true, "yelp": false},
        "tech_stack": ["WordPress", "Google Analytics"],
        "score": 45,
        "signals": ["No Facebook", "No Yelp"],
        "score_breakdown": [
            {"rule": "No Facebook Profile", "points": 20},
            {"rule": "No Yelp Profile", "points": 25},
        ],
    }
  ],
  total: 2,
  page: 1,
  limit: 50
};

export const MOCK_LEAD_DETAIL = MOCK_LEADS_DATA.leads[0];

export const MOCK_RULES_DATA = {
  rules: [
    { "id": "rule_no_website", "name": "NO WEBSITE", "description": "Fires when a business has no website URL on record.", "type": "boolean", "defaultPoints": 40, "points": 40, "enabled": true },
    { "id": "rule_rating_sub_4", "name": "RATING < 4.0", "description": "Fires when average rating is below 4 stars.", "type": "boolean", "defaultPoints": 25, "points": 25, "enabled": true },
    { "id": "rule_low_reviews", "name": "LOW REVIEW COUNT", "description": "Fires when business has fewer than 10 reviews.", "type": "boolean", "defaultPoints": 20, "points": 20, "enabled": true },
    { "id": "rule_no_contact_form", "name": "NO CONTACT FORM", "description": "Fires when business has no clear contact form.", "type": "boolean", "defaultPoints": 13, "points": 13, "enabled": false }
  ]
};

export const MOCK_SUPPRESSION_DATA = {
  suppressions: [
    { "id": "1", "business_name": "MOCK SUPPRESSED LEAD 1", "city": "Austin, TX", "date_suppressed": Date.now(), "reason": "User suppressed" }
  ]
};

export const MOCK_EXPORTS_DATA = {
  exports: [
    { "id": "export-1", "date": Date.now(), "filters": "Score ≥ 75", "status": "READY", "rows": 12 },
    { "id": "export-2", "date": Date.now() - 3600000, "filters": "All Scores", "status": "FAILED", "rows": 0 }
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
