from html.parser import HTMLParser
from django.test import TestCase
from . import test_three_cards


class ReminderCategories(HTMLParser):
    def __init__(self):
        super().__init__()
        self.categories = []
        self.current = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'section' and 'reminder-category' in attrs.get('class', '').split():
            self.current = {'heading': attrs.get('aria-labelledby'), 'articles': []}
            self.categories.append(self.current)
        elif tag == 'article' and self.current is not None:
            self.current['articles'].append(attrs.get('id'))

    def handle_endtag(self, tag):
        if tag == 'section' and self.current is not None:
            self.current = None


class ReminderRowTests(TestCase):
    setUp = test_three_cards.ThreeCardsTests.setUp
    cheque = test_three_cards.ThreeCardsTests.cheque
    post = test_three_cards.ThreeCardsTests.post

    def categories(self):
        parser = ReminderCategories()
        parser.feed(self.client.get('/').content.decode())
        return {item['heading']: item['articles'] for item in parser.categories}

    def test_many_cheques_share_three_categories_and_answer_independent(self):
        due = [self.cheque(days=0, registered_checked=True, spending_destination='other') for _ in range(2)]
        both = [self.cheque(days=4) for _ in range(2)]
        [self.cheque(days=7, registered_checked=True, spending_destination='other') for _ in range(2)]
        cats = self.categories()
        self.assertEqual(set(cats), {'due-category-heading', 'followup-category-heading', 'spending-category-heading'})
        self.assertEqual(set(cats['due-category-heading']), {f'due-cheque-{c.pk}' for c in due})
        self.assertEqual(set(cats['spending-category-heading']), {f'spending-cheque-{c.pk}' for c in both})
        self.assertEqual(len(cats['followup-category-heading']), 4)
        self.assertEqual({x for x in cats['followup-category-heading'] if x}, {f'registration-cheque-{c.pk}' for c in both})
        self.post('due_response', due[0], answer='yes')
        cats = self.categories()
        self.assertEqual(cats['due-category-heading'], [f'due-cheque-{due[1].pk}'])
        self.assertEqual(len(cats['followup-category-heading']), 4)
        self.assertEqual(len(cats['spending-category-heading']), 2)
        self.post('due_response', due[1], answer='yes')
        self.assertNotIn('due-category-heading', self.categories())
        self.post('spending_reminder_response', both[0], choice='not_yet')
        self.assertEqual(self.categories()['spending-category-heading'], [f'spending-cheque-{both[1].pk}'])
        self.post('spending_reminder_response', both[1], choice='not_yet')
        self.assertNotIn('spending-category-heading', self.categories())
        self.assertIn('followup-category-heading', self.categories())

    def test_no_categories_when_no_reminders(self):
        self.assertEqual(self.categories(), {})
        self.assertContains(self.client.get('/'), 'یادآوری فعالی ندارید')

    def test_one_nonempty_category_has_only_one_wrapper(self):
        self.cheque(days=0, registered_checked=True, spending_destination='other')
        self.cheque(days=0, registered_checked=True, spending_destination='other')
        cats = self.categories()
        self.assertEqual(list(cats), ['due-category-heading'])
        self.assertEqual(len(cats['due-category-heading']), 2)

    def test_many_checks_remain_in_their_accessible_scroll_regions(self):
        due = [self.cheque(days=0, registered_checked=True, spending_destination='other') for _ in range(8)]
        undecided = [self.cheque(days=4) for _ in range(8)]
        [self.cheque(days=7, registered_checked=True, spending_destination='other') for _ in range(8)]
        page = self.client.get('/')
        self.assertContains(page, 'class="reminder-category-items" role="region" aria-label="چک‌های سررسید چک" tabindex="0"')
        self.assertContains(page, 'class="reminder-category-items" role="region" aria-label="چک‌های پیگیری چک" tabindex="0"')
        self.assertContains(page, 'class="reminder-category-items" role="region" aria-label="چک‌های هنوز تصمیم نگرفتم" tabindex="0"')
        cats = self.categories()
        self.assertEqual(len(cats['due-category-heading']), 8)
        self.assertEqual(len(cats['followup-category-heading']), 16)
        self.assertEqual(len(cats['spending-category-heading']), 8)
        self.post('due_response', due[-1], answer='yes')
        cats = self.categories()
        self.assertEqual(len(cats['due-category-heading']), 7)
        self.assertEqual(len(cats['followup-category-heading']), 16)
        self.assertEqual(len(cats['spending-category-heading']), 8)
