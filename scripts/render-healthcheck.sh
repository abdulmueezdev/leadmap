#!/bin/bash
RENDER_URL="https://leadmap-api.onrender.com"
curl -s $RENDER_URL/health | jq .
curl -s $RENDER_URL/v1/settings -H "Authorization: Bearer $TEST_TOKEN"
