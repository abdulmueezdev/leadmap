import { useQuery, useMutation } from '@tanstack/react-query';
import { useState, useEffect } from 'react';
import { api } from '../lib/api';
import { MOCK_LEAD_DETAIL } from '../lib/mockData';
import { activeLeads } from '../lib/leadState';

export const MOCK_LEADS_DATA = [
  {
    id: 'lead-001',
    name: 'Tandoori House Lahore',
    city: 'Lahore, Pakistan',
    rating: 3.2,
    reviewCount: 8,
    score: 87,
    signals: ['No Website', 'Low Rating', 'Low Reviews'],
    phone: '+92-42-1234-5678',
    email: null,
    website: null,
    address: '12 Food Street, Lahore',
    hasWebsite: false,
    hasContactForm: false,
    social: { facebook: true, linkedin: false, instagram: false },
    techStack: [],
    aiDraft: null,
    scanId: 'scan-001',
    scanName: 'Restaurants · Lahore',
    createdAt: '2026-06-28T10:00:00Z',
  },
  {
    id: 'lead-002',
    name: 'Windy City Roofing',
    city: 'Chicago, IL, USA',
    rating: 3.8,
    reviewCount: 14,
    score: 47,
    signals: ['Low Rating', 'Low Reviews'],
    phone: '+1-312-555-0192',
    email: 'info@windycityroofing.com',
    website: 'https://windycityroofing.com',
    address: '450 N Michigan Ave, Chicago',
    hasWebsite: true,
    hasContactForm: false,
    social: { facebook: true, linkedin: true, instagram: false },
    techStack: ['WordPress'],
    aiDraft: null,
    scanId: 'scan-002',
    scanName: 'Roofers · Chicago',
    createdAt: '2026-06-27T14:30:00Z',
  },
  {
    id: 'lead-003',
    name: 'Austin Affordable Plumbing',
    city: 'Austin, TX, USA',
    rating: 2.9,
    reviewCount: 5,
    score: 87,
    signals: ['No Website', 'Low Rating', 'Low Reviews'],
    phone: '+1-512-555-0341',
    email: null,
    website: null,
    address: '2200 S Lamar Blvd, Austin',
    hasWebsite: false,
    hasContactForm: false,
    social: { facebook: false, linkedin: false, instagram: false },
    techStack: [],
    aiDraft: null,
    scanId: 'scan-003',
    scanName: 'Plumbers · Austin',
    createdAt: '2026-06-26T09:15:00Z',
  },
  {
    id: 'lead-004',
    name: 'Smile Bright Dental',
    city: 'Houston, TX, USA',
    rating: 3.5,
    reviewCount: 18,
    score: 38,
    signals: ['Low Rating', 'No Contact Form'],
    phone: '+1-713-555-0789',
    email: 'appointments@smilebright.com',
    website: 'https://smilebrightdental.com',
    address: '8800 Bellaire Blvd, Houston',
    hasWebsite: true,
    hasContactForm: false,
    social: { facebook: true, linkedin: false, instagram: true },
    techStack: ['Squarespace'],
    aiDraft: null,
    scanId: 'scan-004',
    scanName: 'Dentists · Houston',
    createdAt: '2026-06-25T11:00:00Z',
  },
  {
    id: 'lead-005',
    name: 'The Coffee Bean London',
    city: 'London, UK',
    rating: 4.2,
    reviewCount: 32,
    score: 0,
    signals: [],
    phone: '+44-20-7946-0958',
    email: 'hello@coffeebeanlondon.co.uk',
    website: 'https://coffeebeanlondon.co.uk',
    address: '42 Covent Garden, London',
    hasWebsite: true,
    hasContactForm: true,
    social: { facebook: true, linkedin: true, instagram: true },
    techStack: ['Shopify'],
    aiDraft: null,
    scanId: 'scan-005',
    scanName: 'Coffee Shops · London',
    createdAt: '2026-06-24T08:45:00Z',
  },
  {
    id: 'lead-006',
    name: 'Dubai Fitness Hub',
    city: 'Dubai, UAE',
    rating: 3.1,
    reviewCount: 11,
    score: 60,
    signals: ['Low Rating', 'Low Reviews', 'No Contact Form'],
    phone: '+971-4-555-8901',
    email: null,
    website: null,
    address: 'Sheikh Zayed Rd, Dubai',
    hasWebsite: false,
    hasContactForm: false,
    social: { facebook: true, linkedin: false, instagram: true },
    techStack: [],
    aiDraft: null,
    scanId: 'scan-006',
    scanName: 'Gyms · Dubai',
    createdAt: '2026-06-23T16:20:00Z',
  },
  {
    id: 'lead-007',
    name: 'Toronto Legal Partners',
    city: 'Toronto, ON, Canada',
    rating: 4.5,
    reviewCount: 45,
    score: 0,
    signals: [],
    phone: '+1-416-555-2345',
    email: 'contact@torontolegal.ca',
    website: 'https://torontolegal.ca',
    address: '100 King St W, Toronto',
    hasWebsite: true,
    hasContactForm: true,
    social: { facebook: false, linkedin: true, instagram: false },
    techStack: ['Wix'],
    aiDraft: null,
    scanId: 'scan-007',
    scanName: 'Lawyers · Toronto',
    createdAt: '2026-06-22T13:10:00Z',
  },
  {
    id: 'lead-008',
    name: 'Sydney Roof Masters',
    city: 'Sydney, Australia',
    rating: 2.5,
    reviewCount: 7,
    score: 87,
    signals: ['No Website', 'Low Rating', 'Low Reviews'],
    phone: '+61-2-5556-7890',
    email: null,
    website: null,
    address: '88 Pitt St, Sydney',
    hasWebsite: false,
    hasContactForm: false,
    social: { facebook: false, linkedin: false, instagram: false },
    techStack: [],
    aiDraft: null,
    scanId: 'scan-008',
    scanName: 'Roofers · Sydney',
    createdAt: '2026-06-21T07:30:00Z',
  },
  {
    id: 'lead-009',
    name: 'Lahore Electric Solutions',
    city: 'Lahore, Pakistan',
    rating: 3.7,
    reviewCount: 16,
    score: 38,
    signals: ['Low Rating', 'No Contact Form'],
    phone: '+92-42-9876-5432',
    email: 'info@lahoreelectric.pk',
    website: 'https://lahoreelectric.pk',
    address: '45 Mall Rd, Lahore',
    hasWebsite: true,
    hasContactForm: false,
    social: { facebook: true, linkedin: false, instagram: false },
    techStack: ['Custom HTML'],
    aiDraft: null,
    scanId: 'scan-009',
    scanName: 'Electricians · Lahore',
    createdAt: '2026-06-20T10:00:00Z',
  },
  {
    id: 'lead-010',
    name: 'Chicago Burger Joint',
    city: 'Chicago, IL, USA',
    rating: 4.1,
    reviewCount: 28,
    score: 13,
    signals: ['No Contact Form'],
    phone: '+1-312-555-4567',
    email: 'eat@chicagoburger.com',
    website: 'https://chicagoburger.com',
    address: '123 W Randolph St, Chicago',
    hasWebsite: true,
    hasContactForm: false,
    social: { facebook: true, linkedin: false, instagram: true },
    techStack: ['React'],
    aiDraft: null,
    scanId: 'scan-010',
    scanName: 'Restaurants · Chicago',
    createdAt: '2026-06-19T18:45:00Z',
  },
  {
    id: 'lead-011',
    name: 'Austin Family Dental',
    city: 'Austin, TX, USA',
    rating: 3.4,
    reviewCount: 12,
    score: 38,
    signals: ['Low Rating', 'No Contact Form'],
    phone: '+1-512-555-8765',
    email: null,
    website: null,
    address: '3500 N Lamar Blvd, Austin',
    hasWebsite: false,
    hasContactForm: false,
    social: { facebook: true, linkedin: false, instagram: false },
    techStack: [],
    aiDraft: null,
    scanId: 'scan-011',
    scanName: 'Dentists · Austin',
    createdAt: '2026-06-18T09:30:00Z',
  },
  {
    id: 'lead-012',
    name: 'Dubai Auto Garage',
    city: 'Dubai, UAE',
    rating: 3.9,
    reviewCount: 22,
    score: 25,
    signals: ['Low Rating'],
    phone: '+971-4-555-1234',
    email: 'service@dubaiauto.ae',
    website: 'https://dubaiauto.ae',
    address: 'Al Quoz Industrial Area, Dubai',
    hasWebsite: true,
    hasContactForm: true,
    social: { facebook: true, linkedin: true, instagram: false },
    techStack: ['WordPress'],
    aiDraft: null,
    scanId: 'scan-012',
    scanName: 'Auto Repair · Dubai',
    createdAt: '2026-06-17T14:00:00Z',
  },
];

export const useLeads = (filters) => {
  const { scoreMin, scoreMax, signal, scanId, search, page = 1, limit = 50 } = filters;
  const [localActiveLeads, setLocalActiveLeads] = useState(activeLeads);
  
  useEffect(() => {
    setLocalActiveLeads([...activeLeads]);
  }, [activeLeads.length]);
  
  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ['leads', filters],
    queryFn: async () => {
      const params = new URLSearchParams();
      if (scoreMin) params.append('score_min', scoreMin);
      if (scoreMax) params.append('score_max', scoreMax);
      if (signal && signal !== 'All Signals') params.append('signal', signal);
      if (scanId && scanId !== 'All Scans') params.append('scan_id', scanId);
      if (search) params.append('search', search);
      params.append('page', page);
      params.append('limit', limit);
      
      const res = await api.get(`/api/leads?${params.toString()}`);
      // map backend snake_case to frontend camelCase
      const mappedLeads = res.data.leads.map(lead => ({
        ...lead,
        reviewCount: lead.review_count,
        techStack: lead.tech_stack,
        scoreBreakdown: lead.score_breakdown
      }));
      return {
        ...res.data,
        leads: mappedLeads
      };
    },
    staleTime: 60 * 1000,
    retry: 0,
  });

  const safeData = isError ? (() => {
    let mockLeads = localActiveLeads;
    
    if (search) {
      const lowerSearch = search.toLowerCase();
      mockLeads = mockLeads.filter(l => 
        l.name.toLowerCase().includes(lowerSearch) || 
        (l.city && l.city.toLowerCase().includes(lowerSearch))
      );
    }
    
    if (scoreMin !== undefined) mockLeads = mockLeads.filter(l => l.score >= scoreMin);
    if (scoreMax !== undefined) mockLeads = mockLeads.filter(l => l.score <= scoreMax);
    
    if (signal && signal !== 'All Signals' && signal !== 'Any Signal') {
      const sigLower = signal.toLowerCase();
      mockLeads = mockLeads.filter(l => l.signals.some(s => s.toLowerCase() === sigLower));
    }

    if (scanId && scanId !== 'All Scans') {
      mockLeads = mockLeads.filter(l => l.scanId === scanId || l.scanName === scanId);
    }

    return {
      total: mockLeads.length,
      page: 1,
      limit: 50,
      leads: mockLeads
    };
  })() : data;

  return {
    data: safeData,
    isLoading: isLoading && !isError,
    isError,
    error,
    refetch
  };
};

export const useLeadDetail = (id) => {
  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ['lead', id],
    queryFn: async () => {
      const res = await api.get(`/api/leads/${id}`);
      return {
        ...res.data,
        reviewCount: res.data.review_count,
        techStack: res.data.tech_stack,
        scoreBreakdown: res.data.score_breakdown
      };
    },
    enabled: !!id,
    staleTime: 2 * 60 * 1000,
    retry: 0,
  });

  const safeData = isError ? {
    ...MOCK_LEAD_DETAIL,
    reviewCount: MOCK_LEAD_DETAIL.review_count,
    techStack: MOCK_LEAD_DETAIL.tech_stack,
    scoreBreakdown: MOCK_LEAD_DETAIL.score_breakdown
  } : data;

  return {
    data: safeData,
    isLoading: isLoading && !isError,
    isError,
    error,
    refetch
  };
};

export const useGenerateEmail = () => {
  return useMutation({
    mutationFn: async (leadId) => {
      const res = await api.post(`/api/leads/${leadId}/generate-email`);
      return res.data;
    },
  });
};
