from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('shop', '0019_add_four_oz_gift_jar'),
    ]

    operations = [
        migrations.CreateModel(
            name='NewsletterSubscriber',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('email', models.EmailField(max_length=254, unique=True)),
                ('first_name', models.CharField(blank=True, max_length=100)),
                ('source', models.CharField(choices=[('footer', 'Signup box (every page)'), ('page', 'Newsletter page'), ('order', 'Order form checkbox')], default='footer', help_text='Where on the site they signed up', max_length=20)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('unsubscribed_at', models.DateTimeField(blank=True, help_text='Set when they unsubscribe; leave them out of every send', null=True)),
            ],
            options={
                'verbose_name': 'Newsletter Subscriber',
                'verbose_name_plural': 'Newsletter Subscribers',
                'ordering': ['-created_at'],
            },
        ),
    ]
