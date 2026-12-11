const charityCampaignList = document.querySelector('#charity-campaign-list');
const charityContributionDialog = document.querySelector('#charity-contribution-dialog');
const charityCategoryLabels = {
  food_distribution: 'Food distribution',
  education_support: 'Education support',
  disaster_relief: 'Disaster relief',
  community_development: 'Community development',
  environmental_activities: 'Environmental activities',
  support_people_in_need: 'Support for people in need',
};

function renderCharityCampaigns(campaigns) {
  if (!charityCampaignList) return;
  charityCampaignList.innerHTML = campaigns.length
    ? campaigns.map(campaign => {
      const goal = Number(campaign.required_amount) || 0;
      const raised = Number(campaign.raised_amount) || 0;
      const remaining = Math.max(0, goal - raised);
      const progress = goal ? Math.min(100, Math.round(raised / goal * 100)) : 0;
      const image = campaign.image_data
        ? `<img src="${safe(campaign.image_data)}" alt="Campaign: ${safe(campaign.title)}">`
        : '<div class="request-card-placeholder" aria-hidden="true">♡</div>';
      const action = campaign.is_owner
        ? '<p class="privacy-note">Your campaign</p>'
        : remaining
          ? `<button class="button button-small" type="button" data-charity-support="${safe(campaign.id)}" data-charity-title="${safe(campaign.title)}">Simulate contribution</button>`
          : '<p class="privacy-note">The simulated campaign goal has been reached.</p>';
      const organizer = campaign.account_type === 'Organization'
        ? `<a href="/organizations/${safe(campaign.organizer_id)}">${safe(campaign.organizer)}</a>${campaign.organizer_description ? `<p>${safe(campaign.organizer_description)}</p>` : ''}`
        : `<b>${safe(campaign.organizer)}</b>`;
      return `<article class="request-card">${image}<div class="request-card-body"><span class="request-kind">${safe(charityCategoryLabels[campaign.category] || 'Community cause')}</span><h3>${safe(campaign.title)}</h3><p>${safe(campaign.description)}</p><p>Organized by ${organizer}</p><div class="request-progress" role="progressbar" aria-label="Simulated campaign support progress" aria-valuemin="0" aria-valuemax="${goal}" aria-valuenow="${Math.min(raised, goal)}"><span style="width:${progress}%"></span></div><p class="progress-note">Simulated support: ৳${safe(raised)} of ৳${safe(goal)}. No money received.</p>${action}</div></article>`;
    }).join('')
    : '<div class="empty-state">No approved charity campaigns are available yet.</div>';
}

async function loadCharityCampaigns() {
  const response = await fetch('/api/charity-campaigns');
  if (!response.ok) throw new Error('Charity campaigns could not be loaded. Please try again.');
  renderCharityCampaigns(await response.json());
}

if (charityCampaignList) {
  charityCampaignList.innerHTML = '<div class="empty-state">Loading approved campaigns…</div>';
  loadCharityCampaigns().catch(error => {
    charityCampaignList.innerHTML = `<div class="empty-state">${safe(error.message)}</div>`;
  });
}

document.querySelector('#charity-campaign-form')?.addEventListener('submit', async event => {
  event.preventDefault();
  const form = event.currentTarget;
  if (!form.reportValidity()) return;
  try {
    const formData = new FormData(form);
    const payload = Object.fromEntries(formData);
    payload.requiredAmount = Number(payload.requiredAmount);
    payload.imageData = await imageAsData(document.querySelector('#charity-campaign-image')?.files[0]);
    const result = await sendJson('/api/charity-campaigns', payload);
    form.reset();
    toast(result.message);
  } catch (error) {
    toast(error.message);
  }
});

charityCampaignList?.addEventListener('click', event => {
  if (!(event.target instanceof Element)) return;
  const button = event.target.closest('[data-charity-support]');
  if (!button) return;
  document.querySelector('#charity-contribution-campaign-id').value = button.dataset.charitySupport;
  document.querySelector('#charity-contribution-title').textContent = `Support ${button.dataset.charityTitle}`;
  charityContributionDialog?.showModal();
});

document.querySelector('#charity-contribution-form')?.addEventListener('submit', async event => {
  event.preventDefault();
  const form = event.currentTarget;
  if (!form.reportValidity()) return;
  const campaignId = document.querySelector('#charity-contribution-campaign-id').value;
  try {
    const result = await sendJson(
      `/api/charity-campaigns/${campaignId}/contributions`,
      { amount: Number(new FormData(form).get('amount')) },
    );
    form.reset();
    charityContributionDialog?.close();
    toast(result.message);
    await loadCharityCampaigns();
  } catch (error) {
    toast(error.message);
  }
});
